"""Central config: model id, env keys, room-ownership roster, Anthropic client.

Nothing secret lives here — keys come from the environment at runtime.
"""
import os

try:
    from dotenv import load_dotenv
    load_dotenv()  # load .env for local dev; no-op if absent
except Exception:
    pass

# Model the spec asked for (Claude Sonnet 4.6). Overridable via env.
MODEL = os.environ.get("COVERAGE_MODEL", "claude-sonnet-4-6")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY")

EATON_DOCS_DIR = os.environ.get("EATON_DOCS_DIR", "./eaton_docs")

# Domains already "owned" by a human in the room. The thesis: you need 2 people
# + a swarm of on-demand experts, not 8 people. The generalist account person
# (HCL - CP) owns no specialist domain by default, so detected gaps route to
# experts. Set ROOM_OWNED_DOMAINS=power_systems_electrical,finance_market etc.
# to simulate a specialist being present (that domain then won't spawn).
ROOM_OWNED_DOMAINS = {
    d.strip()
    for d in os.environ.get("ROOM_OWNED_DOMAINS", "").split(",")
    if d.strip()
}


def get_client():
    """Return an Anthropic client, or raise a clear error if the key is missing."""
    import anthropic

    if not ANTHROPIC_API_KEY:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Add it to your environment (or .env) "
            "before running detection or experts."
        )
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
