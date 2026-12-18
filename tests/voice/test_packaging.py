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


def test_missing_piper_falls_back_to_kokoro(monkeypatch) -> None:
    # Piper est la voix choisie, mais il reste optionnel : sans lui, l'appel marche
    # quand même, avec Kokoro.
    pytest.importorskip("pipecat")
    from app.voice import services
    from app.voice.config import VoiceSettings

    monkeypatch.setitem(sys.modules, "pipecat.services.piper.tts", None)
    built: list[float] = []

    class FakeKokoro:
        def __init__(self, *, voice, speed, text_transforms):
            built.append(speed)

    monkeypatch.setattr(services, "KokoroLatamTTS", FakeKokoro)
    voice = VoiceSettings(_env_file=None, tts_engine="piper")
    assert isinstance(services.create_tts(voice, 0.9), FakeKokoro)
    assert built == [0.9]


def test_piper_is_the_default_voice_and_follows_the_level_speed(monkeypatch) -> None:
    pytest.importorskip("pipecat")
    from app.voice import services
    from app.voice.config import VoiceSettings

    voice = VoiceSettings(_env_file=None)
    assert (voice.tts_engine, voice.piper_voice) == ("piper", "es_MX-claude-high")
    captured: dict = {}

    class FakePiper:
        class Settings:
            def __init__(self, **kwargs):
                captured.update(kwargs)

        def __init__(self, **kwargs):
            pass

    import pipecat.services.piper.tts as piper_tts

    monkeypatch.setattr(piper_tts, "PiperTTSService", FakePiper)
    monkeypatch.setattr(services.Path, "is_file", lambda self: True)
    services.create_tts(voice, 0.8)
    assert captured == {"voice": "es_MX-claude-high", "length_scale": 1.25}
