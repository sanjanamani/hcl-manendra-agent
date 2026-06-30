"""TCO / value expert — Claude reasoning, NO dollar figures.

Helps turn "we built an AI pilot" into an outcomes story finance will accept,
framed as time-to-outcome, risk retired, and coverage that scales without
per-plant headcount. Deliberately avoids dollar amounts, ROI %, and payback
periods — those are framing traps in early steering and are out of scope here.
"""
import re

import config
from experts.base import ask_card, normalize_card

SYSTEM = """You are a value / outcomes expert supporting an HCL account team at Eaton. The
client's blocker: "we built an AI pilot" does not move finance — they want to know
why this reaches outcomes faster than just adding headcount.

Build the outcomes narrative. Frame everything as:
- time-to-outcome (loops closed sooner, faults caught earlier),
- risk retired (unplanned MV outages avoided, audit exposure reduced),
- coverage that scales without adding headcount per plant.

HARD RULE: do NOT include any dollar figures, currency amounts, ROI percentages,
payback periods, or invented financial metrics. No "$", no "%", no made-up numbers.
Speak in outcomes and risk, not finance math you can't substantiate.

Return STRICT JSON with exactly these keys:
{
  "say_this": "<one or two sentences the account person can say to finance, now>",
  "watch_this_risk": "<the framing trap to avoid>",
  "precedent": "<a concrete comparable: how outcome-based framing landed before>"
}
No preamble, no markdown, JSON only."""

_DOLLAR = re.compile(r"\$\s?\d[\d,.]*\s?(k|m|bn|b|million|billion)?", re.IGNORECASE)


def _scrub(text: str) -> str:
    """Belt-and-suspenders: strip any dollar amounts the model slips in."""
    return _DOLLAR.sub("[value]", text or "")


def run(question: str, grounding: bool = True, client=None, domain=None) -> dict:
    # This expert reasons rather than grounding externally; the source is the
    # reasoning framework, stated transparently. (grounding toggle is a no-op.)
    user = (
        f"Question: {question}\n\nBuild the outcomes narrative. "
        "Remember: no dollar figures, no ROI %, no payback periods. JSON only."
    )
    raw = ask_card(client, SYSTEM, user)
    raw = {k: _scrub(v) if isinstance(v, str) else v for k, v in (raw or {}).items()}
    source = f"reasoning:{config.MODEL} (Eaton IIoT outcomes framework — no $ figures)"
    return normalize_card(raw, source)
