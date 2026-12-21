"""Tests for startup and the health check."""

from pathlib import Path

from fastapi.testclient import TestClient


def test_health_reports_sqlite_vec(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["sqlite_vec"].startswith("v")


def test_startup_creates_db_in_data_dir(
    client: TestClient, data_dir: Path
) -> None:
    assert (data_dir / "app.db").is_file()
