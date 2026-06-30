"""The detection node — the brain of the swarm.

Reads ONE transcript chunk at a time and decides whether it contains a domain
expertise gap. The system prompt below is used VERBATIM as specified.
"""
import json
import re

import config

# ---------------------------------------------------------------------------
# VERBATIM detection system prompt — do not rewrite.
# ---------------------------------------------------------------------------
DETECTION_SYSTEM_PROMPT = """You are the orchestrator for a meeting-expertise swarm. You read one chunk of a
client-meeting transcript at a time. Your only job is to decide whether this chunk
contains a DOMAIN EXPERTISE GAP — a moment where answering well requires specialist
depth that a generalist account person in the room would not reliably have.

Fire ONLY when ALL of these are true:
1. A substantive domain question, claim, or decision point is present (not greeting,
   scheduling, small talk, or agreement/acknowledgement).
2. Handling it well requires specialist knowledge in one of these domains:
   competitive_market, power_systems_electrical, iiot_sensors_maintenance,
   finance_market, supply_chain, agentic_platforms, or an OTHER domain you name.
3. The chunk implies the topic is open/unresolved — a question asked, an objection
   raised, a "we'd need to check," a claim that should be verified, or a comparison
   requested.

Do NOT fire when:
- The chunk is logistics, rapport, restating, or agreement.
- The topic was already resolved earlier in the transcript.
- It's a generic statement with no decision or question riding on it.

When you fire, output strict JSON:
{ "fire": true, "domain": "<one domain key>", "question": "<the specific question the
expert must answer, in one sentence>", "why": "<one clause: why the room likely can't
answer this unaided>" }

When you do not fire, output: { "fire": false }

Bias toward silence. A meeting should trigger a handful of experts, not one per line.
If you are firing on most chunks, you are wrong."""


def _extract_json(text: str) -> dict:
    """Pull the first JSON object out of the model's reply, defensively."""
    text = text.strip()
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
    return {"fire": False}


def detect_chunk(chunk: dict, handled_domains=None, client=None) -> dict:
    """Run the detection node on a single chunk.

    Returns a dict: {"fire": False} or
    {"fire": True, "domain", "question", "why"}.
    `handled_domains` lets the model know what was already resolved earlier so it
    can stay silent on repeats.
    """
    if client is None:
        client = config.get_client()

    handled_note = ""
    if handled_domains:
        handled_note = (
            "\n\nAlready resolved earlier in this meeting (do NOT re-fire these "
            "domains): " + ", ".join(sorted(set(handled_domains)))
        )

    user_msg = (
        f"Transcript chunk:\n{chunk['speaker']}: {chunk['text']}"
        f"{handled_note}\n\nRespond with strict JSON only."
    )

    resp = client.messages.create(
        model=config.MODEL,
        max_tokens=400,
        system=DETECTION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    result = _extract_json(text)
    if not isinstance(result, dict) or "fire" not in result:
        return {"fire": False}
    return result
