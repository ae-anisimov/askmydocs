"""All SQL of the application.

Functions take an open connection and do not commit: the caller decides
where a transaction starts and ends (``with conn:``).
"""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY,
    -- Original file name for PDFs, user-given title for pasted text.
    title       TEXT    NOT NULL,
    kind        TEXT    NOT NULL CHECK (kind IN ('pdf', 'text')),
    size_bytes  INTEGER NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'processing'
                CHECK (status IN ('processing', 'ready', 'error')),
    error       TEXT,
    created_at  TEXT    NOT NULL
                DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

DOCUMENT_COLUMNS = "id, title, kind, size_bytes, status, error, created_at"


def create_schema(conn: sqlite3.Connection) -> None:
    """Create missing tables.

    There are no migrations: after a schema change delete the database
    file and upload the documents again.
    """
    conn.executescript(SCHEMA)


def get_vec_version(conn: sqlite3.Connection) -> str:
    """Return the version of the loaded sqlite-vec extension."""
    (version,) = conn.execute("SELECT vec_version()").fetchone()
    return version


def insert_document(
    conn: sqlite3.Connection, title: str, kind: str, size_bytes: int
) -> int:
    """Insert a document in ``processing`` status and return its id."""
    # RETURNING instead of cursor.lastrowid, which is typed int | None.
    (document_id,) = conn.execute(
        "INSERT INTO documents (title, kind, size_bytes) VALUES (?, ?, ?) "
        "RETURNING id",
        (title, kind, size_bytes),
    ).fetchone()
    return document_id


def set_document_size(
    conn: sqlite3.Connection, document_id: int, size_bytes: int
) -> sqlite3.Row:
    """Store the size once the file is fully written.

    Returns:
        The updated document row.
    """
    return conn.execute(
        "UPDATE documents SET size_bytes = ? WHERE id = ? "
        f"RETURNING {DOCUMENT_COLUMNS}",
        (size_bytes, document_id),
    ).fetchone()


def get_document(
    conn: sqlite3.Connection, document_id: int
) -> sqlite3.Row | None:
    """Return a document by id, or ``None`` if there is none."""
    return conn.execute(
        f"SELECT {DOCUMENT_COLUMNS} FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()


def list_documents(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return all documents, newest first."""
    return conn.execute(
        f"SELECT {DOCUMENT_COLUMNS} FROM documents ORDER BY id DESC"
    ).fetchall()


def delete_document(conn: sqlite3.Connection, document_id: int) -> bool:
    """Delete a document; return whether it existed."""
    cursor = conn.execute(
        "DELETE FROM documents WHERE id = ?", (document_id,)
    )
    return cursor.rowcount > 0


def fail_processing_documents(conn: sqlite3.Connection, error: str) -> int:
    """Move every ``processing`` document to ``error``.

    Returns:
        The number of documents changed.
    """
    cursor = conn.execute(
        "UPDATE documents SET status = 'error', error = ? "
        "WHERE status = 'processing'",
        (error,),
    )
    return cursor.rowcount
