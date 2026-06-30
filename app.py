"""Coverage — a meeting copilot that fills expertise gaps in real time.

Streamlit UI: paste/load a transcript on the left; grounded expert cards stream
into the right column as gaps fire; the closed-loop coverage scorecard renders
at the bottom when the run completes. Keys come from env only.
"""
import json
import os

import streamlit as st

import config
from orchestrator import route_domain, run_coverage

st.set_page_config(page_title="Coverage — Meeting Copilot", layout="wide")


def parse_transcript(text: str):
    """Accept a JSON array of {speaker, text}, or plain 'Speaker: line' lines."""
    text = text.strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return [
                {"speaker": d.get("speaker", "?"), "text": d.get("text", "")}
                for d in data if isinstance(d, dict)
            ]
    except Exception:
        pass
    chunks = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            spk, txt = line.split(":", 1)
            chunks.append({"speaker": spk.strip(), "text": txt.strip()})
        else:
            chunks.append({"speaker": "?", "text": line})
    return chunks


def render_card(card: dict, header: str = "") -> None:
    with st.container(border=True):
        if header:
            st.markdown(f"**{header}**")
        st.markdown(f"🗣️ **Say this** — {card['say_this']}")
        st.markdown(f"⚠️ **Watch this risk** — {card['watch_this_risk']}")
        st.markdown(f"📌 **Precedent** — {card['precedent']}")
        src = card.get("source") or "⛔ NO SOURCE (bug)"
        st.caption(f"Source: {src}")


PRETTY = {
    "competitive_market": "competitive",
    "power_systems_electrical": "power systems",
    "iiot_sensors_maintenance": "IIoT",
    "finance_market": "finance",
    "supply_chain": "supply chain",
    "agentic_platforms": "agentic platforms",
}


def render_scorecard(sc: dict) -> None:
    if not sc:
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Expertise gaps surfaced", sc.get("gaps_surfaced", 0))
    c2.metric("Closed in-room (loops closed live)", sc.get("closed_in_room", 0))
    c3.metric("Flagged for follow-up", sc.get("follow_ups", 0))
    st.markdown(f"**{sc.get('headline', '')}**")
    domains = sc.get("domains_covered", [])
    if domains:
        st.markdown("domains covered: " + ", ".join(PRETTY.get(d, d) for d in domains))


# --- Sidebar / status -------------------------------------------------------
with st.sidebar:
    st.header("Status")
    st.write("Anthropic key:", "✅ set" if config.ANTHROPIC_API_KEY else "❌ missing")
    st.write("Tavily key:", "✅ set" if config.TAVILY_API_KEY else "❌ missing")
    st.write("Model:", f"`{config.MODEL}`")
    if config.ROOM_OWNED_DOMAINS:
        st.write("Room owns:", ", ".join(sorted(config.ROOM_OWNED_DOMAINS)))
    st.caption("Set keys via env vars / Render dashboard. Never commit them.")


st.title("Coverage")
st.caption(
    "Detects the moments where the people in the room lack the domain depth to "
    "handle a topic well, spawns a grounded expert, and closes loops live. "
    "Thesis: 2 people + a swarm of on-demand experts, not 8 people."
)

left, right = st.columns([1, 1], gap="large")

with left:
    st.subheader("Transcript")
    seed = ""
    if st.button("Load seed transcript (Eaton)"):
        if os.path.exists("transcript.json"):
            seed = open("transcript.json").read()
            st.session_state["transcript_box"] = seed
    st.text_area(
        "Paste meeting transcript (JSON array or 'Speaker: text' lines)",
        height=360, key="transcript_box",
        placeholder='[{"speaker": "...", "text": "..."}]  or  Speaker: text',
    )
    grounding_on = st.toggle(
        "Live grounding ON", value=True,
        help="A/B the experts: grounding ON pulls live Tavily / RAG sources; "
             "OFF answers from the model alone so you can confirm grounding "
             "actually changes the output.",
    )
    run = st.button("Run", type="primary")

with right:
    st.subheader("Expert cards")
    cards_area = st.container()

detect_expander = st.expander("Per-chunk detection log", expanded=False)
st.divider()
st.subheader("Coverage scorecard")
scorecard_area = st.container()


if run:
    transcript = parse_transcript(st.session_state.get("transcript_box", ""))
    if not transcript:
        st.warning("Paste or load a transcript first.")
    elif not config.ANTHROPIC_API_KEY:
        st.error("ANTHROPIC_API_KEY is not set — detection needs it. "
                 "Add it to the environment and rerun.")
    else:
        client = config.get_client()
        fired_count = {"n": 0}

        def on_event(kind, data):
            if kind == "detection":
                with detect_expander:
                    if data["fired"]:
                        st.markdown(
                            f"🔥 **[{data['chunk_index']:02d}] FIRE** · "
                            f"`{data['domain']}` → `{route_domain(data['domain'])}`  \n"
                            f"_{data['speaker']}_: {data['text']}  \n"
                            f"↳ {data['question']}"
                        )
                    else:
                        st.markdown(
                            f"·· silent · _{data['speaker']}_: {data['text']}"
                        )
            elif kind == "card":
                fired_count["n"] += 1
                with cards_area:
                    if data.get("card") is None:
                        st.info(
                            f"`{data['domain']}` — owned by a human in the room; "
                            "no expert spawned."
                        )
                        return
                    status = data["status"].replace("_", " ")
                    render_card(
                        data["card"],
                        header=f"{PRETTY.get(data['domain'], data['domain'])} · "
                               f"{data['expert']} · {status}",
                    )

        with st.spinner("Reading transcript, detecting gaps, spawning experts…"):
            final = run_coverage(transcript, grounding=grounding_on,
                                 client=client, on_event=on_event)

        with scorecard_area:
            render_scorecard(final.get("scorecard", {}))
        if fired_count["n"] == 0:
            with cards_area:
                st.success("No expertise gaps fired — the room could handle it all.")
