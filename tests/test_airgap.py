"""Tests for the air-gap guard, store, retrieval and the assistant."""
from __future__ import annotations

import socket

from airgap.chat import Assistant
from airgap.guard import AirgapBreach, AirgapGuard
from airgap.llm import ExtractiveBackend
from airgap.store import DocumentStore, chunk, tokenize


POLICY = "Customers can return any product within 15 days of purchase with the original bill."
PRICES = "Wireless mouse costs 499 rupees. Mechanical keyboard costs 2499 rupees."


def test_chunk_respects_word_limit():
    text = " ".join(f"Sentence number {i} has exactly five words." for i in range(20))
    for c in chunk(text, max_words=30):
        assert len(tokenize(c)) <= 30


def test_store_search_finds_right_passage(tmp_path):
    store = DocumentStore(tmp_path)
    store.ingest_text("policy.md", POLICY)
    store.ingest_text("prices.md", PRICES)
    hits = store.search("how much is the mechanical keyboard")
    assert hits and hits[0]["source"] == "prices.md"
    hits = store.search("return a product")
    assert hits and hits[0]["source"] == "policy.md"


def test_store_persists(tmp_path):
    store = DocumentStore(tmp_path)
    store.ingest_text("policy.md", POLICY)
    reloaded = DocumentStore(tmp_path)
    assert reloaded.stats()["passages"] == store.stats()["passages"]
    assert reloaded.search("return product")


def test_guard_blocks_outbound():
    with AirgapGuard() as guard:
        try:
            socket.create_connection(("203.0.113.10", 443), timeout=1)
        except AirgapBreach:
            pass
        else:  # pragma: no cover
            raise AssertionError("expected AirgapBreach")
    assert "203.0.113.10" in guard.blocked


def test_guard_allows_loopback():
    with AirgapGuard():
        # connecting to a closed loopback port fails with ConnectionRefused, not a breach
        try:
            socket.create_connection(("127.0.0.1", 1), timeout=1)
        except AirgapBreach:  # pragma: no cover
            raise AssertionError("loopback must not be blocked")
        except OSError:
            pass


def test_assistant_answers_with_citations(tmp_path):
    assistant = Assistant(tmp_path, backend=ExtractiveBackend())
    assistant.ingest_text = None  # ensure we go through the file path API
    doc = tmp_path / "policy.md"
    doc.write_text(POLICY)
    n = assistant.ingest(doc)
    assert n >= 1
    result = assistant.ask("how many days do I have to return a product?")
    assert "15 days" in result["answer"]
    assert "policy.md" in result["sources"]
    assert result["offline"] is True
    assert result["backend"] == "extractive"


def test_assistant_says_when_it_does_not_know(tmp_path):
    assistant = Assistant(tmp_path, backend=ExtractiveBackend())
    result = assistant.ask("what is the meaning of life?")
    assert "could not find" in result["answer"].lower()


def test_audit_log_records_questions(tmp_path):
    assistant = Assistant(tmp_path, backend=ExtractiveBackend())
    doc = tmp_path / "prices.md"
    doc.write_text(PRICES)
    assistant.ingest(doc)
    assistant.ask("price of wireless mouse")
    log = assistant.audit_log()
    assert any(r["kind"] == "ask" and "wireless mouse" in r["question"] for r in log)
    assert any(r["kind"] == "ingest" for r in log)
