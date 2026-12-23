"""Tests for background indexing.

TestClient returns only after background tasks finish, so the status is
final right after the upload.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import store
from app.config import get_settings
from app.db import connect
from app.main import app
from app.providers.base import ProviderError
from app.providers.factory import get_embedder
from app.services.indexing import index_document
from tests.fakes import FakeEmbedder
from tests.pdf import make_pdf


@pytest.fixture
def conn(client: TestClient, data_dir: Path) -> Iterator[sqlite3.Connection]:
    with closing(connect(data_dir / "app.db")) as connection:
        yield connection


def add_pdf(client: TestClient, data: bytes) -> dict:
    response = client.post("/documents", files={"file": ("a.pdf", data)})
    assert response.status_code == 201
    (document,) = client.get("/documents").json()
    return document


def count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_pdf_is_indexed_with_pages(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    document = add_pdf(client, make_pdf("First", "Second"))

    assert document["status"] == "ready"
    rows = conn.execute("SELECT page, text FROM chunks ORDER BY id")
    assert [tuple(row) for row in rows] == [(1, "First"), (2, "Second")]
    assert count(conn, "vec_chunks") == 2


def test_pasted_text_is_indexed_without_page(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    client.post("/documents/text", json={"title": "t", "text": "Привет"})

    (document,) = client.get("/documents").json()
    assert document["status"] == "ready"
    row = conn.execute("SELECT page, text FROM chunks").fetchone()
    assert tuple(row) == (None, "Привет")


def test_pdf_without_text_becomes_error(client: TestClient) -> None:
    document = add_pdf(client, make_pdf(""))

    assert document["status"] == "error"
    assert "No text" in document["error"]


def test_provider_error_leaves_no_chunks(
    client: TestClient, conn: sqlite3.Connection, embedder: FakeEmbedder
) -> None:
    embedder.error = ProviderError("Rate limit")

    document = add_pdf(client, make_pdf("First"))

    assert (document["status"], document["error"]) == ("error", "Rate limit")
    assert count(conn, "chunks") == count(conn, "vec_chunks") == 0


def test_failed_write_is_rolled_back(
    client: TestClient,
    conn: sqlite3.Connection,
    embedder: FakeEmbedder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The second vector has a wrong size, so vec0 rejects it.
    monkeypatch.setattr(
        embedder, "embed_documents", lambda *_: [[[1.0] * 768, [1.0]]]
    )

    document = add_pdf(client, make_pdf("First", "Second"))

    assert document["status"] == "error"
    assert count(conn, "chunks") == count(conn, "vec_chunks") == 0


def test_missing_api_key_becomes_error(client: TestClient) -> None:
    app.dependency_overrides[get_embedder] = lambda: None

    document = add_pdf(client, make_pdf("First"))

    assert document["status"] == "error"
    assert "GEMINI_API_KEY" in document["error"]


def test_delete_removes_chunks_and_vectors(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    document = add_pdf(client, make_pdf("First"))

    client.delete(f"/documents/{document['id']}")

    assert count(conn, "chunks") == count(conn, "vec_chunks") == 0


def test_deleting_document_stops_its_indexing(
    client: TestClient,
    conn: sqlite3.Connection,
    embedder: FakeEmbedder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with conn:
        document_id = store.insert_document(conn, "a", "text", 5)["id"]
    uploads = get_settings().uploads_dir
    uploads.mkdir()
    (uploads / f"{document_id}.txt").write_text("Hello")
    batches_sent = []

    def embed_documents(
        title: str, texts: list[str]
    ) -> Iterator[list[list[float]]]:
        for number in range(3):
            batches_sent.append(number)
            if number == 1:
                client.delete(f"/documents/{document_id}")
            yield [[1.0] * 768]

    monkeypatch.setattr(embedder, "embed_documents", embed_documents)

    index_document(get_settings(), embedder, document_id)

    assert batches_sent == [0, 1]
    assert client.get("/documents").json() == []
    assert count(conn, "chunks") == count(conn, "vec_chunks") == 0
    assert list(uploads.iterdir()) == []


def test_duplicate_pdf_returns_existing_document(
    client: TestClient, conn: sqlite3.Connection, data_dir: Path
) -> None:
    document = add_pdf(client, make_pdf("First"))

    # Same content under another name.
    response = client.post(
        "/documents", files={"file": ("copy.pdf", make_pdf("First"))}
    )

    assert response.status_code == 200
    assert response.json() == document
    assert count(conn, "documents") == count(conn, "chunks") == 1
    assert len(list((data_dir / "uploads").iterdir())) == 1


def test_different_pdfs_are_not_duplicates(
    client: TestClient, conn: sqlite3.Connection
) -> None:
    for text in ("First", "Second"):
        client.post("/documents", files={"file": ("a.pdf", make_pdf(text))})

    assert count(conn, "documents") == 2


def test_uploading_failed_pdf_again_retries_it(
    client: TestClient, conn: sqlite3.Connection, embedder: FakeEmbedder
) -> None:
    embedder.error = ProviderError("Rate limit")
    failed = add_pdf(client, make_pdf("First"))
    embedder.error = None

    retried = add_pdf(client, make_pdf("First"))

    assert failed["status"] == "error"
    assert retried["id"] == failed["id"]
    assert (retried["status"], retried["error"]) == ("ready", None)
    assert count(conn, "chunks") == 1


def test_deleted_pdf_can_be_uploaded_again(client: TestClient) -> None:
    document = add_pdf(client, make_pdf("First"))
    client.delete(f"/documents/{document['id']}")

    assert add_pdf(client, make_pdf("First"))["status"] == "ready"
