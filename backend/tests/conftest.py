"""Shared pytest fixtures configuring isolated temporary storage and SQLite DB per test session."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db.database import init_db
from app.main import create_app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate database, uploads, outputs, and sample dir inside tmp_path."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test_resq.db"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "outputs"))
    monkeypatch.setenv("ENABLE_MODEL_PRELOAD", "false")
    get_settings.cache_clear()
    settings = get_settings()
    settings.ensure_directories()
    init_db(settings.database_path)
    yield settings
    get_settings.cache_clear()


@pytest.fixture()
def api_client(isolated_env) -> TestClient:
    """FastAPI TestClient backed by isolated SQLite and temp storage."""
    app = create_app()
    with TestClient(app) as client:
        yield client
