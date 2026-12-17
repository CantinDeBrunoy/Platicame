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
    assert settings.model_for("tutor") == "gemma3:12b"
    assert settings.model_for("corrector") == "gemma3:12b"
    assert settings.model_for("examiner") == "gemma3:12b"
    assert settings.model_for("evaluator") == "qwen3:14b"


def test_settings_env_override(monkeypatch) -> None:
    monkeypatch.chdir(Path(__file__).parent)
    monkeypatch.setenv("PLATICAME_MODEL_CORRECTOR", "qwen3:14b")
    monkeypatch.setenv("PLATICAME_OLLAMA_URL", "http://gpu-box:11434")
    settings = Settings()
    assert settings.model_for("corrector") == "qwen3:14b"
    assert settings.ollama_url == "http://gpu-box:11434"


def test_env_example_matches_default_models(monkeypatch) -> None:
    """Le fichier .env.example doit refléter les modèles par défaut."""
    monkeypatch.chdir(Path(__file__).parent)
    example = Path(__file__).parent.parent / ".env.example"
    values = dict(
        line.split("=", 1)
        for line in example.read_text(encoding="utf-8").splitlines()
        if line.startswith("PLATICAME_MODEL_")
    )
    settings = Settings()
    for role in ("tutor", "corrector", "evaluator", "examiner"):
        assert values[f"PLATICAME_MODEL_{role.upper()}"] == settings.model_for(role)
