"""Pydantic models shared by routes and services."""

from datetime import datetime
from typing import ClassVar, Literal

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


class ChatRequest(BaseModel):
    """A question about the documents."""

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    """Where a fragment given to the LLM comes from.

    ``[number]`` in the answer cites it.
    """

    number: int
    document_id: int
    title: str
    page: int | None


class ChatEvent(BaseModel):
    """Base of chat stream events; ``name`` is the SSE event type."""

    name: ClassVar[str]


class SourcesEvent(ChatEvent):
    """All fragments the answer may cite; sent first."""

    name = "sources"
    sources: list[Source]


class DeltaEvent(ChatEvent):
    """The next piece of the answer."""

    name = "delta"
    text: str


class DoneEvent(ChatEvent):
    """The answer is complete."""

    name = "done"


class ErrorEvent(ChatEvent):
    """The stream ended early; the message is for the user."""

    name = "error"
    message: str
