"""Answering a question: search, prompt, streamed answer."""

import logging
import sqlite3
import time
from collections.abc import Iterator

from app import store
from app.providers.base import LLM, Embedder, ProviderError
from app.rag.prompt import SYSTEM_PROMPT, Fragment, build_prompt
from app.schemas import (
    ChatEvent,
    DeltaEvent,
    DoneEvent,
    ErrorEvent,
    Source,
    SourcesEvent,
)

logger = logging.getLogger(__name__)

# About 5000 tokens of context: enough to cover an answer spread over
# several places without burying it in irrelevant text.
TOP_K = 8


def answer(
    conn: sqlite3.Connection,
    embedder: Embedder | None,
    llm: LLM | None,
    question: str,
) -> Iterator[ChatEvent]:
    """Stream the answer: sources, text deltas, then done or error.

    Never raises: the HTTP status is sent before the first event, so an
    error event is the only way to report a failure.
    """
    try:
        yield from _answer(conn, embedder, llm, question)
    except ProviderError as exc:
        logger.warning("Chat: not answered: %s", exc)
        yield ErrorEvent(message=str(exc))
    except Exception:
        logger.exception("Chat: crashed")
        yield ErrorEvent(message="Unexpected error")


def _answer(
    conn: sqlite3.Connection,
    embedder: Embedder | None,
    llm: LLM | None,
    question: str,
) -> Iterator[ChatEvent]:
    if embedder is None or llm is None:
        raise ProviderError("GEMINI_API_KEY is not set")
    started = time.monotonic()
    rows = store.search_chunks(
        conn, embedder.embed_query(question), embedder.model, TOP_K
    )
    if not rows:
        yield ErrorEvent(message="There are no indexed documents yet")
        return
    logger.info(
        "Chat: chunks %s, distances %.3f-%.3f",
        [row["id"] for row in rows],
        rows[0]["distance"],
        rows[-1]["distance"],
    )
    # Known before the answer, so the client can show them at once.
    yield SourcesEvent(
        sources=[
            Source(
                number=number,
                document_id=row["document_id"],
                title=row["title"],
                page=row["page"],
                text=row["text"],
            )
            for number, row in enumerate(rows, start=1)
        ]
    )
    prompt = build_prompt(
        question,
        [Fragment(row["title"], row["page"], row["text"]) for row in rows],
    )
    length = 0
    for text in llm.stream(SYSTEM_PROMPT, prompt):
        length += len(text)
        yield DeltaEvent(text=text)
    yield DoneEvent()
    logger.info(
        "Chat: answered, %s characters in %.1f s",
        length,
        time.monotonic() - started,
    )
