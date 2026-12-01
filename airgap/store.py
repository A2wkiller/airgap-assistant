"""Document store and TF-IDF retrieval, pure stdlib.

Documents are chunked into passages, indexed with TF-IDF over word tokens,
and persisted as JSON so a small business can back up the whole "brain" by
copying one directory. No embeddings service, no network, no dependencies.
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

_WORD = re.compile(r"[a-z0-9]+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_HEADER = re.compile(r"^#{1,3}\s+", re.MULTILINE)

# Common words carry no signal on a small corpus and swamp the ranking.
STOPWORDS = frozenset(
    "a an and are as at be by for from has have how i in is it of on or so "
    "the to was what when which who will with you your we our they them "
    "do does did can could should would much many me my his her its their get gets got".split()
)


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def chunk(text: str, max_words: int = 80) -> list[str]:
    """Split into sentence-aligned chunks of at most max_words.

    Markdown headers start a new chunk so sections stay whole and small,
    which keeps retrieval precise.
    """
    text = _HEADER.sub("\n\n", text)
    sentences = _SENTENCE.split(text.strip())
    chunks, current, count = [], [], 0
    for sentence in sentences:
        words = len(tokenize(sentence))
        if count + words > max_words and current:
            chunks.append(" ".join(current))
            current, count = [], 0
        current.append(sentence)
        count += words
    if current:
        chunks.append(" ".join(current))
    return [c for c in chunks if c.strip()]


class DocumentStore:
    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.data_dir / "index.json"
        self.docs: list[dict] = []
        self._tfidf: list[dict[str, float]] = []
        self._idf: dict[str, float] = {}
        self._load()

    # ------------------------------------------------------------ ingestion

    def ingest_file(self, path: str | Path) -> int:
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        return self.ingest_text(path.name, text)

    def ingest_text(self, name: str, text: str) -> int:
        added = 0
        for i, passage in enumerate(chunk(text)):
            self.docs.append({
                "id": len(self.docs),
                "source": name,
                "part": i + 1,
                "text": passage,
                "ingested_at": time.time(),
            })
            added += 1
        self._rebuild()
        self._save()
        return added

    # -------------------------------------------------------------- ranking

    def _rebuild(self) -> None:
        df: dict[str, int] = {}
        tokens_per_doc = [tokenize(d["text"]) for d in self.docs]
        for tokens in tokens_per_doc:
            for term in set(tokens):
                df[term] = df.get(term, 0) + 1
        n = max(len(self.docs), 1)
        self._idf = {t: math.log(1 + n / c) for t, c in df.items()}
        self._tfidf = []
        for tokens in tokens_per_doc:
            counts: dict[str, int] = {}
            for t in tokens:
                counts[t] = counts.get(t, 0) + 1
            total = max(len(tokens), 1)
            self._tfidf.append({t: (c / total) * self._idf[t] for t, c in counts.items()})

    def search(self, query: str, k: int = 4) -> list[dict]:
        """Return the top-k passages with scores, best first."""
        if not self.docs:
            return []
        q_terms = [t for t in tokenize(query) if t not in STOPWORDS]
        if not q_terms:
            return []
        scored = []
        for doc, vec in zip(self.docs, self._tfidf):
            matched = [t for t in q_terms if t in vec]
            if not matched:
                continue
            # coverage rewards passages matching more of the question's terms
            coverage = len(matched) / len(q_terms)
            s = coverage * sum(vec[t] for t in matched)
            scored.append((s, doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{**doc, "score": round(s, 4)} for s, doc in scored[:k]]

    # ----------------------------------------------------------- persistence

    def _save(self) -> None:
        self.index_path.write_text(json.dumps({"docs": self.docs}, indent=1), encoding="utf-8")

    def _load(self) -> None:
        if self.index_path.exists():
            self.docs = json.loads(self.index_path.read_text(encoding="utf-8"))["docs"]
            self._rebuild()

    def stats(self) -> dict:
        sources = sorted({d["source"] for d in self.docs})
        return {"passages": len(self.docs), "sources": sources, "source_count": len(sources)}
