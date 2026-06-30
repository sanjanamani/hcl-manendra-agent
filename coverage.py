"""The closed-loop coverage scorecard.

Headline metric: open loops closed live (gaps answered in-room vs deferred).
Secondary line: domains covered.

Framing rules (enforced here, by construction):
- Everything is expertise COVERAGE — never any individual person's contribution.
  The scorecard must never read as "person X added no value."
- NO DOLLAR VALUES anywhere.
"""

PRETTY = {
    "competitive_market": "competitive",
    "power_systems_electrical": "power systems",
    "iiot_sensors_maintenance": "IIoT",
    "finance_market": "finance",
    "supply_chain": "supply chain",
    "agentic_platforms": "agentic platforms",
}


def _pretty(domain: str) -> str:
    return PRETTY.get(domain, domain.replace("_", " "))


def build_scorecard(gaps: list) -> dict:
    """gaps: list of gap dicts from the orchestrator. A gap with expert=None was
    owned by a human in the room (not a spawned expert) — counted separately."""
    spawned = [g for g in gaps if g.get("expert") is not None]
    owned = [g for g in gaps if g.get("status") == "owned_in_room"]

    closed = [g for g in spawned if g["status"] == "closed_live"]
    follow = [g for g in spawned if g["status"] == "follow_up"]
    domains = []
    for g in spawned:
        if g["domain"] not in domains:
            domains.append(g["domain"])

    n = len(spawned)
    headline = (
        f"{n} expertise gap{'s' if n != 1 else ''} surfaced, "
        f"{len(closed)} closed in-room, "
        f"{len(follow)} flagged for follow-up"
    )
    domains_line = "domains covered: " + ", ".join(_pretty(d) for d in domains)

    return {
        "gaps_surfaced": n,
        "closed_in_room": len(closed),
        "follow_ups": len(follow),
        "owned_in_room": len(owned),
        "domains_covered": domains,
        "headline": headline,
        "domains_line": domains_line,
        # one-line, person-agnostic, dollar-free summary
        "summary": f"{headline}; {domains_line}.",
        "items": spawned,
        "follow_up_items": follow,
    }
