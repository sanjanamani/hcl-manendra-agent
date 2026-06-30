"""Local-folder RAG over HCL's own Eaton deliverables (the moat expert).

Lightweight on purpose: a TF-IDF + cosine-similarity retriever (scikit-learn),
no embedding API key, deploy-friendly on Render. The Retriever interface is kept
clean so it can be swapped for chroma/faiss + embeddings later without touching
the expert. Every retrieved chunk carries its source filename so cards can cite it.
"""
import glob
import os

import config

_SUPPORTED = (".md", ".txt", ".markdown")


def _load_chunks(docs_dir: str):
    """Return list of (text, filename) chunks split on blank lines."""
    chunks = []
    for path in sorted(glob.glob(os.path.join(docs_dir, "*"))):
        if os.path.splitext(path)[1].lower() not in _SUPPORTED:
            continue
        name = os.path.basename(path)
        try:
            raw = open(path, encoding="utf-8").read()
        except Exception:
            continue
        for para in raw.split("\n\n"):
            para = para.strip()
            if len(para) >= 40:  # skip headers/noise
                chunks.append((para, name))
    return chunks


class Retriever:
    def __init__(self, docs_dir: str = None):
        self.docs_dir = docs_dir or config.EATON_DOCS_DIR
        self.chunks = _load_chunks(self.docs_dir)
        self._vectorizer = None
        self._matrix = None
        if self.chunks:
            from sklearn.feature_extraction.text import TfidfVectorizer

            self._vectorizer = TfidfVectorizer(stop_words="english")
            self._matrix = self._vectorizer.fit_transform(
                [c[0] for c in self.chunks]
            )

    def retrieve(self, query: str, k: int = 3):
        """Return top-k [(text, filename, score)] by cosine similarity."""
        if not self.chunks or self._vectorizer is None:
            return []
        from sklearn.metrics.pairwise import cosine_similarity

        qv = self._vectorizer.transform([query])
        sims = cosine_similarity(qv, self._matrix)[0]
        ranked = sorted(
            range(len(sims)), key=lambda i: sims[i], reverse=True
        )[:k]
        out = []
        for i in ranked:
            if sims[i] <= 0.0:
                continue
            out.append((self.chunks[i][0], self.chunks[i][1], float(sims[i])))
        return out


# Module-level cached retriever over the configured docs dir.
_default = None


def retrieve(query: str, k: int = 3):
    global _default
    if _default is None:
        _default = Retriever()
    return _default.retrieve(query, k=k)
