"""Tests de /api/health et des réglages."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import app
from app.config import Settings


def test_health() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_defaults(monkeypatch) -> None:
    monkeypatch.chdir(Path(__file__).parent)  # pas de .env ici
    settings = Settings()
    assert settings.ollama_url == "http://localhost:11434"
    assert settings.languagetool_url == "http://localhost:8010"
    assert settings.db_path == Path("data/platicame.db")
    assert settings.model_for("tutor") == settings.model_tutor


def test_settings_env_override(monkeypatch) -> None:
    monkeypatch.chdir(Path(__file__).parent)
    monkeypatch.setenv("PLATICAME_MODEL_CORRECTOR", "gemma3:12b")
    monkeypatch.setenv("PLATICAME_OLLAMA_URL", "http://gpu-box:11434")
    settings = Settings()
    assert settings.model_for("corrector") == "gemma3:12b"
    assert settings.ollama_url == "http://gpu-box:11434"
