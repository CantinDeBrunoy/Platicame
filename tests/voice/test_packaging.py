"""Dépendances de la chaîne vocale déclarées dans pyproject.toml."""

import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _extras() -> dict[str, list[str]]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["optional-dependencies"]


def test_pipecat_is_pinned_to_1_18() -> None:
    # app/voice/turns.py dépend d'attributs internes de Pipecat 1.18.
    voice = _extras()["voice"]
    assert any(dep.startswith("pipecat-ai[") and "~=1.18.0" in dep for dep in voice)
    assert any(dep.startswith("nvidia-cublas-cu12>=12.9,<13") for dep in voice)


def test_piper_is_a_separate_optional_extra() -> None:
    # Piper est sous GPL-3.0 : il n'est installé qu'à la demande.
    extras = _extras()
    assert not any("piper" in dep for dep in extras["voice"])
    assert any("piper" in dep for dep in extras["voice-piper"])


def test_missing_piper_gives_a_clear_error(monkeypatch) -> None:
    pytest.importorskip("pipecat")
    from app.voice import services
    from app.voice.config import VoiceSettings

    monkeypatch.setitem(sys.modules, "pipecat.services.piper.tts", None)
    voice = VoiceSettings(_env_file=None, tts_engine="piper")
    with pytest.raises(ImportError, match="voice-piper"):
        services.create_tts(voice, 1.0)
