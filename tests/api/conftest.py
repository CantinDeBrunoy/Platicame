"""Fixtures de l'API : application branchée sur une base SQLite temporaire."""

from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_ollama_transport
from app.api.main import app
from app.config import Settings, get_settings
from app.db.connection import connect
from app.db.demo import seed_demo


def _unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Ollama injoignable (test)", request=request)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "sub" / "platicame.db"


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    """Client sur une base vide (créée au démarrage), Ollama injoignable par défaut."""
    settings = Settings(db_path=db_path, ollama_url="http://ollama.test")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_ollama_transport] = lambda: httpx.MockTransport(_unreachable)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def seeded_client(client: TestClient, db_path: Path) -> TestClient:
    """Client sur une base remplie avec les données de démonstration."""
    conn = connect(db_path)
    try:
        seed_demo(conn)
    finally:
        conn.close()
    return client
