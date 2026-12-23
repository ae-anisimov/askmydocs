"""Adding and deleting documents: the database row and the file."""

import hashlib
import logging
import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from app import store
from app.config import Settings

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
READ_CHUNK_BYTES = 1024 * 1024


class DocumentError(Exception):
    """Base class for errors the API reports to the client."""


class UnsupportedDocument(DocumentError):
    """The file is not a PDF."""


class DocumentTooLarge(DocumentError):
    """The document exceeds the size limit."""


class DocumentNotFound(DocumentError):
    """No document with this id."""


def document_path(settings: Settings, document_id: int, kind: str) -> Path:
    """Return where a document's file is stored.

    Files are named by id, never by the user-supplied name: no path
    traversal, no clashes between equal names.
    """
    extension = "pdf" if kind == "pdf" else "txt"
    return settings.uploads_dir / f"{document_id}.{extension}"


def add_pdf(
    conn: sqlite3.Connection,
    settings: Settings,
    filename: str,
    file: BinaryIO,
) -> tuple[sqlite3.Row, bool]:
    """Store an uploaded PDF, unless the same file is already stored.

    Files are compared by content, so a renamed copy is a duplicate too.
    A duplicate of a failed document restarts it: uploading the file
    again is the natural way to retry.

    Args:
        conn: Database connection.
        settings: Application settings.
        filename: Original file name, kept as the document title.
        file: The uploaded file, seekable.

    Returns:
        The document row and whether it needs indexing.

    Raises:
        UnsupportedDocument: The name or the content is not a PDF.
        DocumentTooLarge: The file exceeds the size limit.
    """
    # The extension and Content-Type are chosen by the client; the first
    # bytes of the content are a more honest check.
    if not filename.lower().endswith(".pdf"):
        raise UnsupportedDocument("Only PDF files can be uploaded")
    if file.read(len(PDF_MAGIC)) != PDF_MAGIC:
        raise UnsupportedDocument("The file is not a valid PDF")
    file.seek(0)
    size, file_hash = _measure(file, settings)
    file.seek(0)

    def write(path: Path) -> None:
        with path.open("wb") as target:
            shutil.copyfileobj(file, target)

    document = _add_document(
        conn, settings, filename, "pdf", size, write, file_hash
    )
    if document is not None:
        return document, True
    with conn:
        document = store.restart_failed_document(conn, file_hash)
    if document is not None:
        logger.info("Document %s: failed before, retrying", document["id"])
        return document, True
    document = store.get_document_by_hash(conn, file_hash)
    if document is None:
        # Deleted by another request a moment ago: start over.
        file.seek(0)
        return add_pdf(conn, settings, filename, file)
    logger.info("Document %s: same file uploaded again", document["id"])
    return document, False


def add_text(
    conn: sqlite3.Connection, settings: Settings, title: str, text: str
) -> sqlite3.Row:
    """Store pasted text as a document in ``processing`` status.

    Raises:
        DocumentTooLarge: The text exceeds the size limit.
    """
    data = text.encode("utf-8")
    if len(data) > settings.max_document_bytes:
        raise DocumentTooLarge(_too_large_message(settings))

    def write(path: Path) -> None:
        path.write_bytes(data)

    document = _add_document(conn, settings, title, "text", len(data), write)
    # Without a hash there is nothing to conflict with.
    assert document is not None
    return document


def list_documents(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return all documents, newest first."""
    return store.list_documents(conn)


def get_document_file(
    conn: sqlite3.Connection, settings: Settings, document_id: int
) -> tuple[sqlite3.Row, Path]:
    """Return a document's row and the path of its file.

    Raises:
        DocumentNotFound: No document with this id, or its file is lost.
    """
    document = store.get_document(conn, document_id)
    if document is not None:
        path = document_path(settings, document_id, document["kind"])
        if path.is_file():
            return document, path
    raise DocumentNotFound(f"Document {document_id} not found")


def delete_document(
    conn: sqlite3.Connection, settings: Settings, document_id: int
) -> None:
    """Delete a document's row and file.

    Raises:
        DocumentNotFound: No document with this id.
    """
    document = store.get_document(conn, document_id)
    if document is None:
        raise DocumentNotFound(f"Document {document_id} not found")
    with conn:
        store.delete_document(conn, document_id)
    # The row goes first: a leftover file is invisible to the user,
    # a row without its file would be a broken document.
    document_path(settings, document_id, document["kind"]).unlink(
        missing_ok=True
    )
    logger.info("Document %s: deleted", document_id)


def _add_document(
    conn: sqlite3.Connection,
    settings: Settings,
    title: str,
    kind: str,
    size: int,
    write: Callable[[Path], None],
    file_hash: str | None = None,
) -> sqlite3.Row | None:
    """Insert the row and write the file as one unit.

    The id is needed for the file name, so the row is inserted first;
    the file is written inside the same transaction. If writing fails,
    the transaction rolls back and the partial file is removed, so a
    row never exists without its file and vice versa.

    Args:
        write: Writes the file to the given path.

    Returns:
        The new row, or ``None`` if the hash is already in the database.
    """
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    path: Path | None = None
    try:
        with conn:
            document = store.insert_document(
                conn, title, kind, size, file_hash
            )
            if document is not None:
                path = document_path(settings, document["id"], kind)
                write(path)
    except BaseException:
        if path is not None:
            path.unlink(missing_ok=True)
        raise
    if document is not None:
        logger.info(
            "Document %s: added, %s, %s bytes", document["id"], kind, size
        )
    return document


def _measure(file: BinaryIO, settings: Settings) -> tuple[int, str]:
    """Return the size and SHA-256 of a stream, reading it in chunks.

    Raises:
        DocumentTooLarge: The stream exceeds the size limit.
    """
    size = 0
    digest = hashlib.sha256()
    while chunk := file.read(READ_CHUNK_BYTES):
        size += len(chunk)
        if size > settings.max_document_bytes:
            raise DocumentTooLarge(_too_large_message(settings))
        digest.update(chunk)
    return size, digest.hexdigest()


def _too_large_message(settings: Settings) -> str:
    return f"Document is larger than {settings.max_document_mb} MB"
