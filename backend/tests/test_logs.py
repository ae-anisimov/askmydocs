"""Tests for the log file."""

from pathlib import Path

from fastapi.testclient import TestClient

from tests.fakes import FakeEmbedder


def test_indexing_is_logged_without_document_text(
    client: TestClient, tmp_path: Path
) -> None:
    client.post(
        "/documents/text", json={"title": "My title", "text": "My secret"}
    )

    log = (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")
    assert "INFO app.services.documents: Document 1: added" in log
    assert "Document 1: ready" in log
    assert "secret" not in log and "My title" not in log


def test_crash_is_logged_with_traceback(
    client: TestClient, tmp_path: Path, embedder: FakeEmbedder
) -> None:
    embedder.error = RuntimeError("boom")

    client.post("/documents/text", json={"title": "t", "text": "text"})

    log = (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")
    assert "Document 1: indexing crashed" in log
    assert "Traceback" in log and "RuntimeError: boom" in log
