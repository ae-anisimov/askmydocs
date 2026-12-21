"""Document endpoints: upload a PDF, add pasted text, list, delete."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile

from app.config import Settings, get_settings
from app.db import get_db
from app.schemas import DocumentOut, TextDocumentIn
from app.services import documents

router = APIRouter(prefix="/documents", tags=["documents"])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.post("", status_code=201)
def upload_pdf(
    file: UploadFile, conn: Db, settings: AppSettings
) -> DocumentOut:
    """Upload one PDF file; it stays ``processing`` until indexed."""
    try:
        row = documents.add_pdf(
            conn, settings, file.filename or "document.pdf", file.file
        )
    except documents.UnsupportedDocument as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except documents.DocumentTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    return DocumentOut.model_validate(dict(row))


@router.post("/text", status_code=201)
def add_text(
    body: TextDocumentIn, conn: Db, settings: AppSettings
) -> DocumentOut:
    """Add pasted text as a document; it stays ``processing`` until indexed."""
    try:
        row = documents.add_text(conn, settings, body.title, body.text)
    except documents.DocumentTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    return DocumentOut.model_validate(dict(row))


@router.get("")
def list_documents(conn: Db) -> list[DocumentOut]:
    """List all documents with their statuses, newest first."""
    return [
        DocumentOut.model_validate(dict(row))
        for row in documents.list_documents(conn)
    ]


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: int, conn: Db, settings: AppSettings
) -> Response:
    """Delete a document and its file."""
    try:
        documents.delete_document(conn, settings, document_id)
    except documents.DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)
