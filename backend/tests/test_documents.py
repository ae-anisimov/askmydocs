"""Tests for adding, listing and deleting documents."""

from contextlib import closing
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import store
from app.config import get_settings
from app.db import connect
from app.main import app

# Enough to be accepted; indexing is covered in test_indexing.py.
PDF_BYTES = b"%PDF-1.4\nfake body\n%%EOF\n"


def upload(client: TestClient, name: str, data: bytes) -> httpx2.Response:
    return client.post(
        "/documents", files={"file": (name, data, "application/pdf")}
    )


def test_upload_pdf_saves_file_by_id(
    client: TestClient, data_dir: Path
) -> None:
    response = upload(client, "report.pdf", PDF_BYTES)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "report.pdf"
    assert body["kind"] == "pdf"
    assert body["status"] == "processing"
    assert body["size_bytes"] == len(PDF_BYTES)
    path = data_dir / "uploads" / f"{body['id']}.pdf"
    assert path.read_bytes() == PDF_BYTES


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("notes.txt", PDF_BYTES),
        ("fake.pdf", b"just text, not a pdf"),
    ],
)
def test_upload_rejects_non_pdf(
    client: TestClient, data_dir: Path, name: str, data: bytes
) -> None:
    response = upload(client, name, data)

    assert response.status_code == 415
    assert client.get("/documents").json() == []


def test_upload_rejects_too_large_file(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ASKMYDOCS_MAX_DOCUMENT_MB", "1")
    with TestClient(app) as client:
        data = PDF_BYTES + b"x" * (1024 * 1024)
        response = upload(client, "big.pdf", data)

        assert response.status_code == 413
        # Neither a row nor a file is left behind.
        assert client.get("/documents").json() == []
        assert not (data_dir / "uploads").exists()


def test_add_text_saves_txt_file(
    client: TestClient, data_dir: Path
) -> None:
    response = client.post(
        "/documents/text", json={"title": "Notes", "text": "Привет, мир"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Notes"
    assert body["kind"] == "text"
    path = data_dir / "uploads" / f"{body['id']}.txt"
    assert path.read_text(encoding="utf-8") == "Привет, мир"
    assert body["size_bytes"] == len("Привет, мир".encode())


@pytest.mark.parametrize(
    "payload",
    [{"title": "Notes", "text": "   "}, {"title": "", "text": "Some text"}],
)
def test_add_text_rejects_empty_fields(
    client: TestClient, payload: dict[str, str]
) -> None:
    response = client.post("/documents/text", json=payload)

    assert response.status_code == 422


def test_list_documents_newest_first(client: TestClient) -> None:
    first = upload(client, "a.pdf", PDF_BYTES).json()
    second = client.post(
        "/documents/text", json={"title": "b", "text": "text"}
    ).json()

    ids = [doc["id"] for doc in client.get("/documents").json()]

    assert ids == [second["id"], first["id"]]


def test_get_file_opens_in_browser(client: TestClient) -> None:
    pdf = upload(client, "отчёт.pdf", PDF_BYTES).json()
    text = client.post(
        "/documents/text", json={"title": "a", "text": "<b>Привет</b>"}
    ).json()

    pdf_file = client.get(f"/documents/{pdf['id']}/file")
    text_file = client.get(f"/documents/{text['id']}/file")

    assert pdf_file.content == PDF_BYTES
    assert pdf_file.headers["content-type"] == "application/pdf"
    assert pdf_file.headers["content-disposition"].startswith("inline")
    assert text_file.text == "<b>Привет</b>"
    assert text_file.headers["content-type"] == "text/plain; charset=utf-8"


def test_get_missing_file_returns_404(
    client: TestClient, data_dir: Path
) -> None:
    document_id = upload(client, "a.pdf", PDF_BYTES).json()["id"]
    (data_dir / "uploads" / f"{document_id}.pdf").unlink()

    assert client.get(f"/documents/{document_id}/file").status_code == 404
    assert client.get("/documents/999/file").status_code == 404


def test_delete_document_removes_row_and_file(
    client: TestClient, data_dir: Path
) -> None:
    document = upload(client, "a.pdf", PDF_BYTES).json()

    response = client.delete(f"/documents/{document['id']}")

    assert response.status_code == 204
    assert client.get("/documents").json() == []
    assert not (data_dir / "uploads" / f"{document['id']}.pdf").exists()


def test_delete_missing_document_returns_404(client: TestClient) -> None:
    assert client.delete("/documents/999").status_code == 404


def test_startup_fails_interrupted_documents(data_dir: Path) -> None:
    with TestClient(app):
        # As if the server died before the indexing task finished.
        with closing(connect(get_settings().db_path)) as conn, conn:
            row = store.insert_document(conn, "a.pdf", "pdf", 1)

    with TestClient(app) as client:
        (restarted,) = client.get("/documents").json()

    assert restarted["id"] == row["id"]
    assert restarted["status"] == "error"
    assert restarted["error"]
