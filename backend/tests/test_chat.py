"""Tests for the chat stream."""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.base import ProviderError
from app.providers.factory import get_llm
from app.rag.prompt import CITATION_REMINDER
from tests.fakes import FakeEmbedder, FakeLLM
from tests.pdf import make_pdf


def ask(client: TestClient, question: str) -> list[tuple[str, dict]]:
    """Return the stream as (event name, data) pairs."""
    response = client.post("/chat", json={"question": question})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def add_text(client: TestClient, title: str, text: str) -> int:
    response = client.post(
        "/documents/text", json={"title": title, "text": text}
    )
    return response.json()["id"]


def test_answer_is_streamed_after_sources(
    client: TestClient, llm: FakeLLM
) -> None:
    client.post(
        "/documents", files={"file": ("a.pdf", make_pdf("zzz", "cats sleep"))}
    )

    events = ask(client, "cats sleep")

    assert [name for name, _ in events] == [
        "sources",
        "delta",
        "delta",
        "done",
    ]
    best = events[0][1]["sources"][0]
    assert (best["number"], best["title"]) == (1, "a.pdf")
    assert best["page"] == 2
    assert "".join(data["text"] for _, data in events[1:3]) == "Answer [1]"
    # The LLM sees the same numbers as the client.
    assert "[1] (a.pdf, page 2)\ncats sleep" in llm.prompt
    assert llm.prompt.endswith(
        f"Question: cats sleep\n\n{CITATION_REMINDER}"
    )


def test_sources_are_limited_and_ordered(client: TestClient) -> None:
    for number in range(10):
        add_text(client, str(number), "a" * number + "b")

    ((_, data), *_) = ask(client, "b")

    assert [s["number"] for s in data["sources"]] == list(range(1, 9))
    assert data["sources"][0]["title"] == "0"
    assert data["sources"][0]["page"] is None


def test_deleted_document_is_not_found(client: TestClient) -> None:
    document_id = add_text(client, "t", "cats")
    client.delete(f"/documents/{document_id}")

    ((name, data),) = ask(client, "cats")

    assert name == "error"
    assert "no indexed documents" in data["message"]


def test_other_embedding_model_is_not_searched(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    add_text(client, "t", "cats")
    embedder.model = "another"

    assert [name for name, _ in ask(client, "cats")] == ["error"]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ProviderError("Rate limit"), "Rate limit"),
        (RuntimeError("secret detail"), "Unexpected error"),
    ],
)
def test_error_in_the_middle_of_the_answer(
    client: TestClient, llm: FakeLLM, error: Exception, message: str
) -> None:
    add_text(client, "t", "cats")
    llm.error = error

    events = ask(client, "cats")

    assert events[-1] == ("error", {"message": message})
    assert "done" not in [name for name, _ in events]


def test_missing_api_key(client: TestClient) -> None:
    app.dependency_overrides[get_llm] = lambda: None

    ((name, data),) = ask(client, "cats")

    assert name == "error"
    assert "GEMINI_API_KEY" in data["message"]


def test_empty_question_is_rejected(client: TestClient) -> None:
    response = client.post("/chat", json={"question": "  "})

    assert response.status_code == 422
