"""Shared pytest fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture
def data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Point the app at a temporary data dir, never the real one.

    Settings are cached per process, so the cache is cleared before the
    test (to pick up the patched environment) and after it.
    """
    path = tmp_path / "data"
    monkeypatch.setenv("ASKMYDOCS_DATA_DIR", str(path))
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    """Test client; the ``with`` block runs the app lifespan."""
    with TestClient(app) as test_client:
        yield test_client
