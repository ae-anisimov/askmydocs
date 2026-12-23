"""Document endpoints: upload a PDF, add pasted text, list, delete."""

import sqlite3
from typing import Annotated

from fastapi import (
    APIRouter, BackgroundTasks, Depends, HTTPException, Response, UploadFile)
from fastapi.responses import FileResponse

from app.config import Settings, get_settings
from app.db import get_db
from app.providers.base import Embedder
from app.providers.factory import get_embedder
from app.schemas import DocumentOut, TextDocumentIn
from app.services import documents
from app.services.indexing import index_document

router = APIRouter(prefix="/documents", tags=["documents"])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
AppEmbedder = Annotated[Embedder | None, Depends(get_embedder)]


@router.post("", status_code=201)
def upload_pdf(
    file: UploadFile,
    conn: Db,
    settings: AppSettings,
    embedder: AppEmbedder,
    tasks: BackgroundTasks,
    response: Response,
) -> DocumentOut:
    """Upload one PDF file and index it in the background.

    If the same file is already stored, returns the existing document
    with status 200; if its indexing failed, starts it again.
    """
    try:
        row, needs_indexing = documents.add_pdf(
            conn, settings, file.filename or "document.pdf", file.file
        )
    except documents.UnsupportedDocument as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except documents.DocumentTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    if needs_indexing:
        tasks.add_task(index_document, settings, embedder, row["id"])
    else:
        response.status_code = 200
    return DocumentOut.model_validate(dict(row))


@router.post("/text", status_code=201)
def add_text(
    body: TextDocumentIn,
    conn: Db,
    settings: AppSettings,
    embedder: AppEmbedder,
    tasks: BackgroundTasks,
) -> DocumentOut:
    """Add pasted text and index it in the background."""
    try:
        row = documents.add_text(conn, settings, body.title, body.text)
    except documents.DocumentTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    tasks.add_task(index_document, settings, embedder, row["id"])
    return DocumentOut.model_validate(dict(row))


@router.get("")
def list_documents(conn: Db) -> list[DocumentOut]:
    """List all documents with their statuses, newest first."""
    return [
        DocumentOut.model_validate(dict(row))
        for row in documents.list_documents(conn)
    ]


@router.get("/{document_id}/file")
def get_document_file(
    document_id: int, conn: Db, settings: AppSettings
) -> FileResponse:
    """Return the original file for viewing in the browser."""
    try:
        row, path = documents.get_document_file(conn, settings, document_id)
    except documents.DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    is_pdf = row["kind"] == "pdf"
    return FileResponse(
        path,
        media_type="application/pdf" if is_pdf else "text/plain",
        filename=row["title"] if is_pdf else f"{row['title']}.txt",
        # Open in the tab; the default is to download.
        content_disposition_type="inline",
        # The user's text must never be guessed to be an HTML page.
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: int, conn: Db, settings: AppSettings
) -> Response:
    """Delete a document with its file and index; stops its indexing."""
    try:
        documents.delete_document(conn, settings, document_id)
    except documents.DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)
