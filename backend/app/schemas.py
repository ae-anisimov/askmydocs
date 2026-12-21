"""Pydantic models shared by routes and services."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Result of the health check."""

    status: str
    sqlite_vec: str
