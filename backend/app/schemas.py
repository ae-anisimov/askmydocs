"""Pydantic models shared by routes and services."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Result of the health check."""

    status: str
    sqlite_vec: str


class DocumentOut(BaseModel):
    """A document as the API returns it."""

    id: int
    title: str
    kind: Literal["pdf", "text"]
    size_bytes: int
    status: Literal["processing", "ready", "error"]
    error: str | None
    created_at: datetime


class TextDocumentIn(BaseModel):
    """Pasted text to store as a document."""

    # Whitespace-only title or text counts as empty.
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)
