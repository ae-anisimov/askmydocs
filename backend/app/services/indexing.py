"""Background indexing: file -> pages -> chunks -> vectors."""

import logging
import sqlite3
import time
from contextlib import closing

from app import store
from app.config import Settings
from app.db import connect
from app.providers.base import Embedder, ProviderError
from app.rag.chunking import split_pages
from app.rag.extraction import ExtractionError, extract_pages
from app.services.documents import document_path

logger = logging.getLogger(__name__)


def index_document(
    settings: Settings, embedder: Embedder | None, document_id: int
) -> None:
    """Index a document and move it to ``ready`` or ``error``.

    Never raises: it runs after the response is sent, so the document
    status is the only way to report a failure.
    """
    # Its own connection: the request's one must not outlive the request.
    with closing(connect(settings.db_path)) as conn:
        try:
            _index(conn, settings, embedder, document_id)
        except (ExtractionError, ProviderError) as exc:
            logger.warning("Document %s: not indexed: %s", document_id, exc)
            _fail(conn, document_id, str(exc))
        except Exception:
            logger.exception("Document %s: indexing crashed", document_id)
            _fail(conn, document_id, "Unexpected error during indexing")


def _index(
    conn: sqlite3.Connection,
    settings: Settings,
    embedder: Embedder | None,
    document_id: int,
) -> None:
    if embedder is None:
        raise ProviderError("GEMINI_API_KEY is not set")
    document = store.get_document(conn, document_id)
    if document is None:
        return
    path = document_path(settings, document_id, document["kind"])
    started = time.monotonic()
    pages = extract_pages(path.read_bytes(), document["kind"])
    chunks = split_pages(pages)
    logger.info(
        "Document %s: indexing %s chunks from %s pages",
        document_id,
        len(chunks),
        len(pages),
    )
    # The slow network part stays outside the transaction: SQLite has
    # one writer, and holding the lock would block every other request.
    vectors: list[list[float]] = []
    for batch in embedder.embed_documents(
        document["title"], [chunk.text for chunk in chunks]
    ):
        vectors += batch
        # Deleting a document is how the user cancels its indexing.
        if store.get_document(conn, document_id) is None:
            logger.info("Document %s: indexing stopped", document_id)
            return
        logger.info(
            "Document %s: embedded %s/%s",
            document_id,
            len(vectors),
            len(chunks),
        )
    with conn:
        # The document could be deleted after the last check.
        if not store.mark_document_ready(conn, document_id, embedder.model):
            return
        for chunk, vector in zip(chunks, vectors, strict=True):
            store.insert_chunk(
                conn, document_id, chunk.page, chunk.text, vector
            )
    logger.info(
        "Document %s: ready in %.1f s",
        document_id,
        time.monotonic() - started,
    )


def _fail(conn: sqlite3.Connection, document_id: int, error: str) -> None:
    with conn:
        store.mark_document_failed(conn, document_id, error)
