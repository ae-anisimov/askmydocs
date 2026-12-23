"""Chat endpoint: an answer streamed as server-sent events."""

import sqlite3
from collections.abc import Iterable
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.db import get_db
from app.providers.base import LLM, Embedder
from app.providers.factory import get_embedder, get_llm
from app.schemas import ChatRequest
from app.services.chat import answer

router = APIRouter(tags=["chat"])


@router.post("/chat", response_class=EventSourceResponse)
def chat(
    body: ChatRequest,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    embedder: Annotated[Embedder | None, Depends(get_embedder)],
    llm: Annotated[LLM | None, Depends(get_llm)],
) -> Iterable[ServerSentEvent]:
    """Answer a question from the indexed documents.

    Events: ``sources`` with the numbered fragments, ``delta`` with
    pieces of the answer, then ``done``; ``error`` ends the stream
    instead at any point.
    """
    for event in answer(conn, embedder, llm, body.question):
        yield ServerSentEvent(event=event.name, data=event)
