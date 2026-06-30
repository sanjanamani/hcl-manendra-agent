"""Shared expert-card schema + helpers.

Every expert — competitive, eaton_domain, tco_value, dynamic — returns the SAME
structured card. A card with no source is a bug, so we make that explicit.
"""
import json
import re

CARD_KEYS = ("say_this", "watch_this_risk", "precedent", "source")


def normalize_card(raw: dict, source: str) -> dict:
    """Coerce a model's JSON into exactly the 4-key card, stamping the source.

    `source` is the grounding provenance (a Tavily URL or a filename). It is
    authoritative: experts pass the real source here so a hallucinated source
    field in the model output can't override it.
    """
    raw = raw or {}
    card = {
        "say_this": str(raw.get("say_this", "")).strip(),
        "watch_this_risk": str(raw.get("watch_this_risk", "")).strip(),
        "precedent": str(raw.get("precedent", "")).strip(),
        "source": source.strip() if source else str(raw.get("source", "")).strip(),
    }
    return card


def has_source(card: dict) -> bool:
    return bool(card.get("source", "").strip())


def extract_json(text: str) -> dict:
    """Best-effort JSON extraction from a model reply."""
    text = (text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}


def text_of(resp) -> str:
    """Concatenate text blocks from an Anthropic response."""
    return "".join(
        b.text for b in resp.content if getattr(b, "type", "") == "text"
    )


def ask_card(client, system: str, user: str, max_tokens: int = 700) -> dict:
    """Call the model and parse a 4-key card JSON out of the reply.

    Returns the raw parsed dict (caller stamps the authoritative source).
    """
    import config

    if client is None:
        client = config.get_client()
    resp = client.messages.create(
        model=config.MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return extract_json(text_of(resp))
