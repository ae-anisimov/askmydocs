"""Shared pytest fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.providers.factory import get_embedder, get_llm
from tests.fakes import FakeEmbedder, FakeLLM


@pytest.fixture
def data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Point the app at temporary data and log dirs, never the real ones.

    Settings are cached per process, so the cache is cleared before the
    test (to pick up the patched environment) and after it.
    """
    path = tmp_path / "data"
    monkeypatch.setenv("ASKMYDOCS_DATA_DIR", str(path))
    monkeypatch.setenv("ASKMYDOCS_LOG_DIR", str(tmp_path / "logs"))
    # Compose passes the developer's .env to the test container too.
    monkeypatch.delenv("ASKMYDOCS_OFFLINE", raising=False)
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def embedder() -> Iterator[FakeEmbedder]:
    """Replace Gemini in every test, so none can call the real API."""
    fake = FakeEmbedder()
    app.dependency_overrides[get_embedder] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_embedder, None)


@pytest.fixture(autouse=True)
def llm() -> Iterator[FakeLLM]:
    """Replace the Gemini LLM in every test."""
    fake = FakeLLM()
    app.dependency_overrides[get_llm] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_llm, None)


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    """Test client; the ``with`` block runs the app lifespan."""
    with TestClient(app) as test_client:
        yield test_client
