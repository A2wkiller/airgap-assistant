"""The assistant: retrieval + answer backend + audit log, inside the guard."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from .guard import AirgapGuard
from .llm import Backend, default_backend
from .store import DocumentStore


class Assistant:
    def __init__(self, data_dir: str | Path, backend: Backend | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.store = DocumentStore(self.data_dir)
        self.backend = backend or default_backend()
        self.db_path = self.data_dir / "audit.db"
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS audit (
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     ts REAL, kind TEXT, question TEXT, answer TEXT,
                     backend TEXT, sources TEXT)"""
            )

    def _audit(self, kind: str, question: str, answer: str, sources: list[str]) -> None:
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "INSERT INTO audit (ts, kind, question, answer, backend, sources) VALUES (?,?,?,?,?,?)",
                (time.time(), kind, question, answer, self.backend.name, ",".join(sources)),
            )

    def ingest(self, path: str | Path) -> int:
        with AirgapGuard(self.data_dir / "guard.log"):
            n = self.store.ingest_file(path)
        self._audit("ingest", str(path), f"{n} passages", [])
        return n

    def ask(self, question: str, k: int = 4) -> dict:
        """Answer a question. The whole pipeline runs inside the air-gap guard."""
        with AirgapGuard(self.data_dir / "guard.log") as guard:
            passages = self.store.search(question, k=k)
            if passages:
                top = passages[0]["score"]
                used = [p for p in passages if p["score"] >= 0.35 * top]
            else:
                used = []
            answer = self.backend.answer(question, used)
        sources = sorted({p["source"] for p in used})
        self._audit("ask", question, answer, sources)
        return {
            "question": question,
            "answer": answer,
            "sources": sources,
            "backend": self.backend.name,
            "offline": True,
            "blocked_connections": guard.blocked,
        }

    def audit_log(self, limit: int = 50) -> list[dict]:
        with sqlite3.connect(self.db_path) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
