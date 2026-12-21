"""Health check endpoint."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from app import store
from app.db import get_db
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> HealthResponse:
    """Check that the database opens and sqlite-vec is loaded."""
    return HealthResponse(
        status="ok", sqlite_vec=store.get_vec_version(conn)
    )
