"""SQLite connection handling with the sqlite-vec extension."""

import logging
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import sqlite_vec
from fastapi import Depends

from app import store
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


def connect(db_path: Path) -> sqlite3.Connection:
    """Open a connection with sqlite-vec loaded and foreign keys on.

    Args:
        db_path: Path to the database file; created if missing.

    Returns:
        A ready-to-use connection whose rows support access by name.
    """
    # FastAPI may run a sync dependency and the endpoint that uses it in
    # different pool threads. Each connection still serves one request
    # at a time, so disabling the same-thread check is safe here.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    # Foreign keys are off by default in SQLite, per connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path, dimension: int) -> None:
    """Prepare the database file on application startup.

    Switches the file to WAL mode, creates missing tables and fails
    documents whose indexing was interrupted by a restart.

    Args:
        db_path: Path to the database file; created if missing.
        dimension: Size of the embedding vectors.
    """
    conn = connect(db_path)
    try:
        # WAL lets readers work while a background task writes. The mode
        # is stored in the file, so setting it once is enough.
        conn.execute("PRAGMA journal_mode = WAL")
        store.create_schema(conn, dimension)
        # Indexing runs in background tasks, which die with the server:
        # nothing will ever finish a document still in processing.
        with conn:
            interrupted = store.fail_processing_documents(
                conn, "Indexing was interrupted by a server restart"
            )
        if interrupted:
            logger.warning(
                "%s document(s) were interrupted by a restart", interrupted
            )
    finally:
        conn.close()


def get_db(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: a connection per request, closed afterwards."""
    conn = connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()
