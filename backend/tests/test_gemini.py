"""Tests for the Gemini embedder against a mocked HTTP layer."""

import json
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest
from google import genai
from google.genai import types

from app.providers.base import ProviderError
from app.providers.gemini import (
    EMBED_BATCH_SIZE,
    GeminiEmbedder,
    GeminiLLM,
    get_embedder,
)


def make_client(
    handler: Callable[[httpx2.Request], httpx2.Response],
) -> genai.Client:
    """Client whose requests go to the handler and are not retried."""
    return genai.Client(
        api_key="test-key",
        http_options=types.HttpOptions(
            httpx_client=httpx2.Client(
                transport=httpx2.MockTransport(handler)
            ),
        ),
    )


def make_embedder(
    handler: Callable[[httpx2.Request], httpx2.Response],
) -> GeminiEmbedder:
    embedder = GeminiEmbedder(
        "test-key", "gemini-embedding-2", 3, texts_per_minute=1_000_000
    )
    embedder._client = embedder._query_client = make_client(handler)
    return embedder


def test_one_vector_per_text_across_batches() -> None:
    sizes = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        items = json.loads(request.content)["requests"]
        sizes.append(len(items))
        assert items[0]["outputDimensionality"] == 3
        text = items[0]["content"]["parts"][0]["text"]
        assert text.startswith("title: Doc | text: ")
        return httpx2.Response(
            200, json={"embeddings": [{"values": [1, 2, 3]}] * len(items)}
        )

    texts = ["text"] * (EMBED_BATCH_SIZE + 1)
    batches = list(make_embedder(handler).embed_documents("Doc", texts))

    assert sizes == [EMBED_BATCH_SIZE, 1]
    assert [len(batch) for batch in batches] == sizes
    assert batches[0][0] == [1, 2, 3]


def test_merged_vector_is_an_error() -> None:
    embedder = make_embedder(
        lambda _: httpx2.Response(
            200, json={"embeddings": [{"values": [1, 2, 3]}]}
        )
    )

    with pytest.raises(ProviderError, match="wrong number"):
        list(embedder.embed_documents("Doc", ["a", "b"]))


def test_api_error_becomes_provider_error() -> None:
    embedder = make_embedder(
        lambda _: httpx2.Response(429, json={"error": {"code": 429}})
    )

    with pytest.raises(ProviderError, match="rate limit"):
        embedder.embed_query("question")


def test_empty_api_key_means_no_embedder(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_embedder.cache_clear()

    assert get_embedder() is None

    get_embedder.cache_clear()


def stream_llm(*events: dict) -> list[str]:
    body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
    llm = GeminiLLM("test-key", "gemini-3.5-flash-lite")
    llm._client = make_client(lambda _: httpx2.Response(200, text=body))
    return list(llm.stream("system", "prompt"))


def test_llm_streams_text() -> None:
    events = [
        {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        for text in ("Hello ", "world")
    ]

    assert stream_llm(*events) == ["Hello ", "world"]


def test_blocked_answer_is_an_error() -> None:
    with pytest.raises(ProviderError, match="empty"):
        stream_llm({"candidates": [{"finishReason": "SAFETY"}]})
