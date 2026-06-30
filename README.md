# Coverage — a meeting copilot that fills expertise gaps in real time

A client meeting is happening (Eaton — industrial / electrical manufacturing). A
transcript is fed in. Coverage reads it, detects the moments where the people in
the room lack the domain depth to handle a topic well, and spawns a grounded
domain expert that returns a short, actionable card. At the end it renders a
closed-loop scorecard: which expertise gaps surfaced, which got answered live,
which became follow-ups.

**Thesis:** you don't need 8 people in a client meeting — you need 2 + a swarm of
on-demand experts, so the meeting closes more loops live and the engagement moves
faster.

Transcript-in is the real, usable v1 (Teams Recap already produces these). No live
audio.

## Architecture (five pieces)

1. **Orchestrator** (`orchestrator.py`) — a LangGraph graph: `detect → route/spawn
   → ground+format (expert) → aggregate`. Detection runs on each chunk; an expert
   is spawned only when a needed domain has no human owner in the room.
2. **Experts** (`experts/`) — three pre-built + one spawner, all returning the same
   card `{say_this, watch_this_risk, precedent, source}`:
   - `competitive.py` — Tavily-grounded, live (Eaton vs Schneider/ABB/Rockwell/Siemens)
   - `eaton_domain.py` — RAG over `./eaton_docs/`, cites the source filename
   - `tco_value.py` — Claude reasoning, **no dollar figures**
   - `dynamic.py` — writes a new expert's system prompt on the fly, grounds on Tavily
3. **Grounding** (`grounding/`) — `tavily_client.py` (live web) + `docs_rag.py`
   (TF-IDF retriever over `./eaton_docs/`). Every card prints its source inline; a
   card with no source is a bug.
4. **Coverage** (`coverage.py`) — the closed-loop scorecard. Headline: open loops
   closed live. Framed as expertise **coverage**, never any individual's value, and
   never in dollars.
5. **App** (`app.py`) — Streamlit. Transcript on the left, expert cards stream into
   the right column as they fire, scorecard at the bottom.

## Routing

| Detected domain | Expert |
|---|---|
| `competitive_market` | competitive (Tavily) |
| `power_systems_electrical`, `iiot_sensors_maintenance` | eaton_domain (RAG) |
| `finance_market` | tco_value (reasoning, no $) |
| `supply_chain`, `agentic_platforms`, any OTHER | dynamic (spawned + Tavily) |

A gap **closes in-room** when a planned expert returns a card backed by a real
ground (live Tavily URL, an `eaton_docs/` file, or the tco outcomes framework).
It's **flagged for follow-up** when grounding fell back to the model alone or the
domain was handled by a dynamically-spawned expert.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then fill in ANTHROPIC_API_KEY and TAVILY_API_KEY
```

Environment variables (never commit real keys):
- `ANTHROPIC_API_KEY` — required (detection + experts)
- `TAVILY_API_KEY` — required for live web grounding (competitive / dynamic)
- `COVERAGE_MODEL` — defaults to `claude-sonnet-4-6`
- `EATON_DOCS_DIR` — defaults to `./eaton_docs`
- `ROOM_OWNED_DOMAINS` — comma-separated domains a human in the room owns (those
  don't spawn an expert). Empty by default = the generalist CP owns nothing.

## Run

```bash
streamlit run app.py                    # the UI
python orchestrator.py                  # CLI, grounding ON
python orchestrator.py --grounding-off  # A/B: experts without live grounding
python orchestrator.py --detect-only    # just print per-chunk detection
```

Drop your real Eaton deliverables (`.md` / `.txt`) into `./eaton_docs/` and the RAG
expert retrieves and cites them by filename automatically.

## Deploy (Render)

`render.yaml` defines a Python web service that runs Streamlit. Set
`ANTHROPIC_API_KEY` and `TAVILY_API_KEY` in the Render dashboard (they are
`sync:false` — not stored in the repo).

## Acceptance checks

1. **Cold run** — restart, load the seed transcript, Run untouched → expert cards
   pop, scorecard renders, zero manual intervention.
2. **Detection precision** — fires only on the planted gaps (competitive,
   power-systems, finance; scale-across-plants is a judgment call), silent on
   greetings/acknowledgements.
3. **Grounding is real** — toggle grounding ON vs OFF; competitive (Tavily) and
   eaton_domain (RAG) produce materially different output, and every card shows its
   source.
4. **Scorecard framing** — reads as coverage / loops closed, never as a person's
   value, no dollar figures.

## Out of scope (by design)

No live audio / ASR. No real CRM writes (a "push to CRM" is a toast/log line only).
No FactSet/S&P/Morningstar — Tavily carries all live grounding.
