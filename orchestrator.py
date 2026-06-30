"""LangGraph orchestrator for the meeting-expertise swarm.

Graph shape: detect -> route/spawn -> ground+format (expert) -> aggregate.

The detection node runs on each transcript chunk. Only when a needed domain has
no human owner in the room do we route to an expert. Experts ground their answer
and return the shared 4-key card; aggregate builds the closed-loop scorecard.

Runnable as a CLI for quick validation:
    python orchestrator.py                  # full run, grounding ON
    python orchestrator.py --grounding-off  # A/B without live grounding
    python orchestrator.py --detect-only    # just print per-chunk detection
"""
from __future__ import annotations

import argparse
import json
import operator
from typing import Annotated, Callable, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

import config
from detection import detect_chunk
from experts.base import has_source, normalize_card

# domain key -> expert module name in experts/
DOMAIN_ROUTING = {
    "competitive_market": "competitive",
    "power_systems_electrical": "eaton_domain",
    "iiot_sensors_maintenance": "eaton_domain",
    "finance_market": "tco_value",
    "supply_chain": "dynamic",
    "agentic_platforms": "dynamic",
}
DEFAULT_EXPERT = "dynamic"  # any OTHER / unplanned domain spins up live
PLANNED_EXPERTS = {"competitive", "eaton_domain", "tco_value"}


def route_domain(domain: str) -> str:
    return DOMAIN_ROUTING.get(domain, DEFAULT_EXPERT)


def run_expert(expert_name: str, detection: dict, grounding: bool, client) -> dict:
    """Dispatch to an expert module's run(question, grounding, client) -> card.

    Falls back to a clearly-labelled placeholder card if the expert module is
    not implemented yet (lets the orchestrator stay runnable phase by phase).
    """
    question = detection.get("question", "")
    domain = detection.get("domain", "")
    try:
        module = __import__(f"experts.{expert_name}", fromlist=["run"])
        card = module.run(question, grounding=grounding, client=client, domain=domain)
        return normalize_card(card, card.get("source", ""))
    except (ImportError, AttributeError):
        return normalize_card(
            {
                "say_this": f"[{expert_name} expert not yet wired] Question: {question}",
                "watch_this_risk": "Expert module pending in a later build phase.",
                "precedent": "—",
            },
            source=f"pending:experts/{expert_name}.py",
        )


def decide_status(expert_name: str, card: dict) -> str:
    """A gap is closed in-room when a planned expert produced a card backed by a
    real ground (a live Tavily URL, an eaton_docs/ filename, or — for the
    reasoning-only tco_value expert — its outcomes framework).

    Flagged for follow-up when: there's no source; the expert was a
    dynamically-spawned one for an unplanned domain; or grounding fell back to
    the model alone (source prefixed 'model:') so it couldn't be verified live.
    """
    if not has_source(card):
        return "follow_up"
    if expert_name not in PLANNED_EXPERTS:
        return "follow_up"
    if card["source"].startswith("model:"):
        return "follow_up"
    return "closed_live"


# --- LangGraph state --------------------------------------------------------
class CoverageState(TypedDict):
    chunks: List[dict]
    idx: int
    grounding: bool
    log: Annotated[List[dict], operator.add]
    gaps: Annotated[List[dict], operator.add]
    handled: Annotated[List[str], operator.add]
    current_detection: Optional[dict]
    scorecard: Optional[dict]


def _build_graph(client):
    def detect_node(state: CoverageState) -> dict:
        i = state["idx"]
        chunk = state["chunks"][i]
        det = detect_chunk(chunk, handled_domains=state.get("handled"), client=client)
        log_entry = {
            "chunk_index": i,
            "speaker": chunk["speaker"],
            "text": chunk["text"],
            "fired": bool(det.get("fire")),
            "domain": det.get("domain"),
            "question": det.get("question"),
            "why": det.get("why"),
        }
        return {"idx": i + 1, "current_detection": det, "log": [log_entry]}

    def expert_node(state: CoverageState) -> dict:
        det = state["current_detection"]
        domain = det.get("domain", "other")

        # Room-ownership gate: skip if a human in the room owns this domain.
        if domain in config.ROOM_OWNED_DOMAINS:
            gap = {
                "domain": domain,
                "question": det.get("question"),
                "why": det.get("why"),
                "expert": None,
                "card": None,
                "status": "owned_in_room",
                "speaker": state["chunks"][state["idx"] - 1]["speaker"],
            }
            return {"gaps": [gap], "handled": [domain]}

        expert_name = route_domain(domain)
        card = run_expert(expert_name, det, state["grounding"], client)
        status = decide_status(expert_name, card)
        gap = {
            "domain": domain,
            "question": det.get("question"),
            "why": det.get("why"),
            "expert": expert_name,
            "card": card,
            "status": status,
            "speaker": state["chunks"][state["idx"] - 1]["speaker"],
        }
        return {"gaps": [gap], "handled": [domain]}

    def aggregate_node(state: CoverageState) -> dict:
        try:
            import coverage
            sc = coverage.build_scorecard(state["gaps"])
        except Exception:
            sc = _basic_scorecard(state["gaps"])
        return {"scorecard": sc}

    def after_detect(state: CoverageState) -> str:
        det = state.get("current_detection") or {}
        if det.get("fire"):
            return "expert"
        return "detect" if state["idx"] < len(state["chunks"]) else "aggregate"

    def after_expert(state: CoverageState) -> str:
        return "detect" if state["idx"] < len(state["chunks"]) else "aggregate"

    g = StateGraph(CoverageState)
    g.add_node("detect", detect_node)
    g.add_node("expert", expert_node)
    g.add_node("aggregate", aggregate_node)
    g.set_entry_point("detect")
    g.add_conditional_edges(
        "detect", after_detect,
        {"expert": "expert", "detect": "detect", "aggregate": "aggregate"},
    )
    g.add_conditional_edges(
        "expert", after_expert,
        {"detect": "detect", "aggregate": "aggregate"},
    )
    g.add_edge("aggregate", END)
    return g.compile()


def _basic_scorecard(gaps: List[dict]) -> dict:
    fired = [g for g in gaps if g.get("expert") is not None]
    closed = [g for g in fired if g["status"] == "closed_live"]
    follow = [g for g in fired if g["status"] == "follow_up"]
    domains = sorted({g["domain"] for g in fired})
    return {
        "gaps_surfaced": len(fired),
        "closed_in_room": len(closed),
        "follow_ups": len(follow),
        "domains_covered": domains,
        "headline": (
            f"{len(fired)} expertise gaps surfaced, {len(closed)} closed in-room, "
            f"{len(follow)} flagged for follow-up"
        ),
        "items": fired,
    }


def run_coverage(
    transcript: List[dict],
    grounding: bool = True,
    client=None,
    on_event: Optional[Callable[[str, dict], None]] = None,
) -> dict:
    """Drive the graph over a transcript. Streams events via on_event(kind, data)
    where kind is 'detection' (per chunk) or 'card' (when an expert fires).
    Returns the final state (including 'gaps' and 'scorecard')."""
    if client is None:
        client = config.get_client()
    graph = _build_graph(client)

    initial: CoverageState = {
        "chunks": transcript,
        "idx": 0,
        "grounding": grounding,
        "log": [],
        "gaps": [],
        "handled": [],
        "current_detection": None,
        "scorecard": None,
    }

    final: dict = {}
    # Stream node-level updates so the UI can render cards as they fire.
    for update in graph.stream(initial, stream_mode="updates",
                               config={"recursion_limit": 200}):
        for node, delta in update.items():
            if on_event:
                for entry in delta.get("log", []) or []:
                    on_event("detection", entry)
                for gap in delta.get("gaps", []) or []:
                    on_event("card", gap)
            for k, v in delta.items():
                if k in ("gaps", "log", "handled"):
                    final[k] = final.get(k, []) + (v or [])
                else:
                    final[k] = v
    return final


# --- CLI --------------------------------------------------------------------
def _cli() -> None:
    parser = argparse.ArgumentParser(description="Coverage orchestrator")
    parser.add_argument("--transcript", default="transcript.json")
    parser.add_argument("--grounding-off", action="store_true",
                        help="A/B: run experts without live grounding.")
    parser.add_argument("--detect-only", action="store_true",
                        help="Only run the detection node per chunk.")
    args = parser.parse_args()

    transcript = json.load(open(args.transcript))
    client = config.get_client()

    if args.detect_only:
        handled: List[str] = []
        for i, chunk in enumerate(transcript):
            det = detect_chunk(chunk, handled_domains=handled, client=client)
            fired = det.get("fire")
            mark = "🔥 FIRE" if fired else "·· silent"
            print(f"[{i:02d}] {mark}  {chunk['speaker']}: {chunk['text'][:60]}")
            if fired:
                print(f"      domain={det.get('domain')}  q={det.get('question')}")
                handled.append(det.get("domain"))
        return

    def on_event(kind, data):
        if kind == "detection":
            mark = "🔥 FIRE" if data["fired"] else "·· silent"
            print(f"[{data['chunk_index']:02d}] {mark}  "
                  f"{data['speaker']}: {data['text'][:55]}")
            if data["fired"]:
                print(f"      domain={data['domain']} -> "
                      f"{route_domain(data['domain'])}  q={data['question']}")
        elif kind == "card":
            c = data.get("card")
            if c is None:
                print(f"   ↳ [{data['domain']}] owned in room — no spawn")
                return
            print(f"   ↳ CARD [{data['domain']} · {data['expert']} · {data['status']}]")
            print(f"      say_this: {c['say_this'][:90]}")
            print(f"      source:   {c['source']}")

    grounding = not args.grounding_off
    print(f"=== Coverage run (grounding {'ON' if grounding else 'OFF'}) ===")
    final = run_coverage(transcript, grounding=grounding, client=client,
                         on_event=on_event)
    sc = final.get("scorecard", {})
    print("\n=== SCORECARD ===")
    print(sc.get("headline", "(no headline)"))
    print("domains covered: " + ", ".join(sc.get("domains_covered", [])))


if __name__ == "__main__":
    _cli()
