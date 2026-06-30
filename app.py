"""Coverage — a meeting copilot that fills expertise gaps in real time.

Phase 0: deployable Streamlit shell with one hardcoded card so we can see the
shape. Later phases wire in the LangGraph orchestrator, the experts, and the
closed-loop scorecard. Keys are read from env vars only — nothing secret here.
"""
import streamlit as st

st.set_page_config(page_title="Coverage — Meeting Copilot", layout="wide")


def render_card(card: dict, header: str = "") -> None:
    """Render the shared expert-card shape: say_this / watch_this_risk /
    precedent / source. Every card MUST show a source inline."""
    with st.container(border=True):
        if header:
            st.markdown(f"**{header}**")
        st.markdown(f"🗣️ **Say this** — {card['say_this']}")
        st.markdown(f"⚠️ **Watch this risk** — {card['watch_this_risk']}")
        st.markdown(f"📌 **Precedent** — {card['precedent']}")
        src = card.get("source") or "⛔ NO SOURCE (bug)"
        st.caption(f"Source: {src}")


# --- Hardcoded sample card (Phase 0 only) ----------------------------------
SAMPLE_CARD = {
    "say_this": (
        "Our predictive-maintenance stack leads with vibration + thermal sensor "
        "fusion on the MV switchgear line, where Schneider's EcoStruxure and ABB "
        "Ability lean on their own breaker telemetry — we're sensor-agnostic, so "
        "we don't lock you into one OEM's hardware."
    ),
    "watch_this_risk": (
        "Don't claim parity on installed base — ABB/Schneider have far more live "
        "deployments. Frame it as flexibility and faster retrofit, not scale."
    ),
    "precedent": (
        "Mirrors the approach used on the first switchgear zone: open sensor layer "
        "feeding a single analytics plane rather than per-OEM silos."
    ),
    "source": "https://example.com/eaton-vs-schneider (placeholder — Tavily wired in Phase 2)",
}


st.title("Coverage")
st.caption(
    "A meeting copilot that fills expertise gaps in real time. Paste a client "
    "transcript on the left; grounded expert cards stream into the right column "
    "as gaps fire; a closed-loop coverage scorecard renders at the bottom."
)

left, right = st.columns([1, 1], gap="large")

with left:
    st.subheader("Transcript")
    st.text_area(
        "Paste meeting transcript (or load transcript.json)",
        height=420,
        key="transcript_box",
        placeholder="Speaker: text...\n(Phase 1 wires this into the detection node.)",
    )
    st.toggle("Live grounding ON", value=True, key="grounding_on",
              help="Phase 2: A/B expert output with grounding on vs off.")
    st.button("Run", type="primary", disabled=True,
              help="Enabled once the orchestrator is wired in Phase 1.")

with right:
    st.subheader("Expert cards")
    st.caption("Phase 0 preview — one hardcoded card to show the shape:")
    render_card(SAMPLE_CARD, header="competitive_market · spawned expert")

st.divider()
st.subheader("Coverage scorecard")
st.info(
    "Renders here when a run completes (Phase 4). Headline metric: open loops "
    "closed live. Framed as expertise coverage — never as any individual's value, "
    "and never in dollars."
)
