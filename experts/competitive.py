"""Competitive expert — Eaton vs Schneider / ABB / Rockwell / Siemens.

Tavily-grounded and live. With grounding ON, claims are anchored to live web
results and the card cites a Tavily URL. With grounding OFF, the model answers
from its own knowledge and the source says so — so you can A/B and confirm the
grounding actually changes the answer.
"""
import config
from experts.base import ask_card, normalize_card
from grounding import tavily_client

SYSTEM = """You are a competitive-intelligence expert supporting an HCL account team in a
live Eaton (industrial / electrical manufacturing) client meeting. Eaton's rivals
include Schneider Electric (EcoStruxure), ABB (ABB Ability), Rockwell Automation,
and Siemens. You help the generalist account person hold their own on competitive
positioning in predictive maintenance, IIoT, and power systems.

You will be given a question and, when available, LIVE WEB SOURCES. Ground every
substantive claim in those sources; do not invent market data. If sources are
absent, answer from general knowledge and be appropriately hedged.

Return STRICT JSON with exactly these keys:
{
  "say_this": "<one or two sentences the account person can say out loud, now>",
  "watch_this_risk": "<the trap to avoid — an overclaim, a weak flank, a place a rival is stronger>",
  "precedent": "<a concrete comparable: a deployment, a pattern, or how this was handled before>"
}
No preamble, no markdown, JSON only."""


def run(question: str, grounding: bool = True, client=None, domain=None) -> dict:
    results = []
    if grounding:
        query = (
            f"{question} Eaton vs Schneider ABB Rockwell Siemens "
            "predictive maintenance IIoT industrial"
        )
        results = tavily_client.search(query, max_results=5)

    if results:
        context = tavily_client.format_results(results)
        source = tavily_client.primary_source(results)
        user = (
            f"Question: {question}\n\nLIVE WEB SOURCES:\n{context}\n\n"
            "Answer grounded in the sources above. JSON only."
        )
    else:
        context_note = (
            "grounding requested but no live results were available"
            if grounding else "live grounding OFF (A/B mode)"
        )
        source = f"model:{config.MODEL} ({context_note})"
        user = (
            f"Question: {question}\n\nNo live sources provided "
            f"({context_note}). Answer from general knowledge. JSON only."
        )

    raw = ask_card(client, SYSTEM, user)
    return normalize_card(raw, source)
