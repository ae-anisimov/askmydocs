"""All SQL of the application.

Functions take an open connection and do not commit: the caller decides
where a transaction starts and ends (``with conn:``).
"""

import sqlite3

import sqlite_vec

# {dimension} is filled from settings: DDL cannot take parameters.
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    -- AUTOINCREMENT never reuses ids: a late indexing task of a deleted
    -- document must not write into a newer one.
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Original file name for PDFs, user-given title for pasted text.
    title       TEXT    NOT NULL,
    kind        TEXT    NOT NULL CHECK (kind IN ('pdf', 'text')),
    size_bytes  INTEGER NOT NULL,
    -- SHA-256 of a PDF; NULL for text, UNIQUE allows many NULLs.
    file_hash   TEXT    UNIQUE,
    status      TEXT    NOT NULL DEFAULT 'processing'
                CHECK (status IN ('processing', 'ready', 'error')),
    error       TEXT,
    -- Vectors of different models are incomparable.
    embed_model TEXT,
    created_at  TEXT    NOT NULL
                DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL
                REFERENCES documents (id) ON DELETE CASCADE,
    -- NULL for pasted text, which has no pages.
    page        INTEGER,
    text        TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS chunks_document_id ON chunks (document_id);

-- rowid is chunks.id.
CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks USING vec0(
    embedding float[{dimension}] distance_metric=cosine
);
"""

DOCUMENT_COLUMNS = "id, title, kind, size_bytes, status, error, created_at"


def create_schema(conn: sqlite3.Connection, dimension: int) -> None:
    """Create missing tables.

    There are no migrations: after a schema change delete the database
    file and upload the documents again.

    Args:
        conn: Database connection.
        dimension: Size of the embedding vectors.
    """
    conn.executescript(SCHEMA.format(dimension=dimension))


def get_vec_version(conn: sqlite3.Connection) -> str:
    """Return the version of the loaded sqlite-vec extension."""
    (version,) = conn.execute("SELECT vec_version()").fetchone()
    return version


def insert_document(
    conn: sqlite3.Connection,
    title: str,
    kind: str,
    size_bytes: int,
    file_hash: str | None = None,
) -> sqlite3.Row | None:
    """Insert a document in ``processing`` status.

    Returns:
        The new row, or ``None`` if a document with the same hash
        already exists.
    """
    return conn.execute(
        "INSERT INTO documents (title, kind, size_bytes, file_hash) "
        "VALUES (?, ?, ?, ?) ON CONFLICT (file_hash) DO NOTHING "
        f"RETURNING {DOCUMENT_COLUMNS}",
        (title, kind, size_bytes, file_hash),
    ).fetchone()


def get_document_by_hash(
    conn: sqlite3.Connection, file_hash: str
) -> sqlite3.Row | None:
    """Return the document with this file hash, if there is one."""
    return conn.execute(
        f"SELECT {DOCUMENT_COLUMNS} FROM documents WHERE file_hash = ?",
        (file_hash,),
    ).fetchone()


def restart_failed_document(
    conn: sqlite3.Connection, file_hash: str
) -> sqlite3.Row | None:
    """Move an ``error`` document back to ``processing``.

    Returns:
        The updated row, or ``None`` if the document is not in ``error``.
    """
    return conn.execute(
        "UPDATE documents SET status = 'processing', error = NULL "
        "WHERE file_hash = ? AND status = 'error' "
        f"RETURNING {DOCUMENT_COLUMNS}",
        (file_hash,),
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
    """Delete a document with its index; return whether it existed."""
    # Virtual tables ignore ON DELETE CASCADE; chunks do not.
    conn.execute(
        "DELETE FROM vec_chunks WHERE rowid IN "
        "(SELECT id FROM chunks WHERE document_id = ?)",
        (document_id,),
    )
    cursor = conn.execute(
        "DELETE FROM documents WHERE id = ?", (document_id,)
    )
    return cursor.rowcount > 0


def insert_chunk(
    conn: sqlite3.Connection,
    document_id: int,
    page: int | None,
    text: str,
    embedding: list[float],
) -> None:
    """Insert a chunk and its vector under the same id."""
    (chunk_id,) = conn.execute(
        "INSERT INTO chunks (document_id, page, text) VALUES (?, ?, ?) "
        "RETURNING id",
        (document_id, page, text),
    ).fetchone()
    conn.execute(
        "INSERT INTO vec_chunks (rowid, embedding) VALUES (?, ?)",
        (chunk_id, sqlite_vec.serialize_float32(embedding)),
    )


def search_chunks(
    conn: sqlite3.Connection,
    embedding: list[float],
    embed_model: str,
    limit: int,
) -> list[sqlite3.Row]:
    """Return the chunks closest to a vector, best first.

    Args:
        conn: Database connection.
        embedding: Vector of the question.
        embed_model: Model of the vector; documents indexed with another
            one are skipped, their distances would be meaningless.
        limit: Maximum number of chunks.
    """
    return conn.execute(
        "SELECT c.id, c.document_id, d.title, c.page, c.text, v.distance "
        "FROM vec_chunks v "
        "JOIN chunks c ON c.id = v.rowid "
        "JOIN documents d ON d.id = c.document_id "
        "WHERE v.embedding MATCH ? AND v.k = ? AND d.embed_model = ? "
        "ORDER BY v.distance",
        (sqlite_vec.serialize_float32(embedding), limit, embed_model),
    ).fetchall()


def mark_document_ready(
    conn: sqlite3.Connection, document_id: int, embed_model: str
) -> bool:
    """Mark a document as indexed; return whether it still exists."""
    cursor = conn.execute(
        "UPDATE documents SET status = 'ready', embed_model = ? "
        "WHERE id = ?",
        (embed_model, document_id),
    )
    return cursor.rowcount > 0


def mark_document_failed(
    conn: sqlite3.Connection, document_id: int, error: str
) -> None:
    """Move a document to ``error`` with a message for the user."""
    conn.execute(
        "UPDATE documents SET status = 'error', error = ? WHERE id = ?",
        (error, document_id),
    )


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
