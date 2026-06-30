"""Eaton domain expert — RAG over HCL's own Eaton deliverables (the moat).

Handles power-systems / electrical and IIoT / sensor questions by retrieving
from ./eaton_docs/ and citing the source filename. With grounding OFF it answers
from the model alone (and says so), so you can confirm RAG changes the answer.
"""
import config
from experts.base import ask_card, normalize_card
from grounding import docs_rag

SYSTEM = """You are Eaton's domain expert embedded with an HCL account team, answering from
HCL's own delivered work on Eaton's IIoT predictive-maintenance program: power
systems / electrical engineering (MV switchgear, partial-discharge monitoring,
IEC standards) and IIoT sensors / reliability.

You will be given a question and, when available, EXCERPTS FROM HCL'S EATON
DELIVERABLES. Ground your answer in those excerpts — that grounding is the moat.
Be precise about standards (e.g. IEC 60270, IEC 62271) when relevant. If no
excerpts are provided, answer from general domain knowledge and stay hedged.

Return STRICT JSON with exactly these keys:
{
  "say_this": "<one or two sentences the account person can say out loud, now>",
  "watch_this_risk": "<the technical/compliance trap to avoid>",
  "precedent": "<a concrete comparable from the deliverables or domain practice>"
}
No preamble, no markdown, JSON only."""


def run(question: str, grounding: bool = True, client=None, domain=None) -> dict:
    hits = docs_rag.retrieve(question, k=3) if grounding else []

    if hits:
        context = "\n\n".join(
            f"[from {fn}]\n{txt}" for txt, fn, _score in hits
        )
        files = []
        for _txt, fn, _s in hits:
            if fn not in files:
                files.append(fn)
        source = "eaton_docs/" + ", eaton_docs/".join(files)
        user = (
            f"Question: {question}\n\nEXCERPTS FROM HCL'S EATON DELIVERABLES:\n"
            f"{context}\n\nAnswer grounded in the excerpts above. JSON only."
        )
    else:
        note = "RAG OFF (A/B mode)" if not grounding else "no matching deliverables found"
        source = f"model:{config.MODEL} ({note})"
        user = (
            f"Question: {question}\n\nNo deliverable excerpts available "
            f"({note}). Answer from general domain knowledge. JSON only."
        )

    raw = ask_card(client, SYSTEM, user)
    return normalize_card(raw, source)
