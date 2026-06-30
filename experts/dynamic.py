"""Dynamic spawner — builds a new expert on the fly for an unplanned domain.

When detection names a domain we didn't pre-build an expert for (supply_chain,
agentic_platforms, or any OTHER domain), this:
  1. writes a specialist system prompt for that domain (the "spawn"),
  2. grounds the answer on live Tavily web results,
  3. returns the same 4-key card.

Because the domain was unplanned and the expertise was assembled live, these
cards are flagged for follow-up by the scorecard rather than counted as
closed-in-room — they're a real answer plus a "have a human confirm this" flag.
"""
import config
from experts.base import ask_card, normalize_card, text_of
from grounding import tavily_client

_SPAWN_SYSTEM = """You write a tight system prompt that turns a general model into a specialist for
ONE domain, to support an HCL account team in a live Eaton (industrial /
electrical manufacturing) client meeting. Output 2-4 sentences defining the
persona's expertise and what a useful in-meeting answer looks like. No preamble."""

_CARD_SYSTEM_TEMPLATE = """{persona}

You will be given a question and, when available, LIVE WEB SOURCES. Ground every
substantive claim in those sources; stay hedged if none are provided.

Return STRICT JSON with exactly these keys:
{{
  "say_this": "<one or two sentences the account person can say out loud, now>",
  "watch_this_risk": "<the trap to avoid>",
  "precedent": "<a concrete comparable>"
}}
No preamble, no markdown, JSON only."""


def _spawn_persona(domain: str, question: str, client) -> str:
    try:
        resp = client.messages.create(
            model=config.MODEL,
            max_tokens=200,
            system=_SPAWN_SYSTEM,
            messages=[{
                "role": "user",
                "content": f"Domain: {domain}\nQuestion in the room: {question}",
            }],
        )
        persona = text_of(resp).strip()
        if persona:
            return persona
    except Exception:
        pass
    return (
        f"You are a specialist in {domain.replace('_', ' ')} supporting an HCL "
        "account team at Eaton. Give a precise, actionable in-meeting answer."
    )


def run(question: str, grounding: bool = True, client=None, domain=None) -> dict:
    if client is None:
        client = config.get_client()
    domain = domain or "other"

    persona = _spawn_persona(domain, question, client)

    results = []
    if grounding:
        results = tavily_client.search(
            f"{question} {domain.replace('_', ' ')} Eaton industrial", max_results=5
        )

    if results:
        context = tavily_client.format_results(results)
        source = tavily_client.primary_source(results)
        user = (
            f"Question: {question}\n\nLIVE WEB SOURCES:\n{context}\n\n"
            "Answer grounded in the sources above. JSON only."
        )
    else:
        note = "spawned expert, no live grounding available"
        source = f"model:{config.MODEL} (dynamic {domain} — {note})"
        user = (
            f"Question: {question}\n\nNo live sources available ({note}). "
            "Answer from general knowledge. JSON only."
        )

    system = _CARD_SYSTEM_TEMPLATE.format(persona=persona)
    raw = ask_card(client, system, user)
    return normalize_card(raw, source)
