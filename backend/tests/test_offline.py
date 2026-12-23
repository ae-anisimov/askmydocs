"""Tests for the offline development mode."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers import fake
from app.providers.factory import get_embedder, get_llm


@pytest.fixture
def offline(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """The app as a developer runs it: no overrides, no API key."""
    monkeypatch.setenv("ASKMYDOCS_OFFLINE", "true")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(fake.time, "sleep", lambda _: None)
    app.dependency_overrides.clear()
    get_embedder.cache_clear()
    get_llm.cache_clear()
    with TestClient(app) as client:
        yield client
    get_embedder.cache_clear()
    get_llm.cache_clear()


def ask(client: TestClient, question: str) -> tuple[list[dict], str]:
    """Return the data of all events and the joined answer."""
    response = client.post("/chat", json={"question": question})
    data = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    return data, "".join(item.get("text", "") for item in data)


def test_offline_mode_answers_from_its_own_storage(
    offline: TestClient, data_dir: Path
) -> None:
    for title, text in (("a", "dogs bark"), ("b", "cats sleep a lot")):
        offline.post("/documents/text", json={"title": title, "text": text})

    data, answer = ask(offline, "how long do cats sleep")

    assert data[0]["sources"][0]["title"] == "b"
    assert "[1][2]" in answer
    assert (data_dir / "offline" / "app.db").is_file()
    assert not (data_dir / "app.db").exists()


def test_offline_commands(offline: TestClient) -> None:
    offline.post("/documents/text", json={"title": "a", "text": "cats"})

    data, answer = ask(offline, "cats /error")
    assert answer and "Test error" in data[-1]["message"]

    _, answer = ask(offline, "cats /empty")
    assert "[" not in answer
