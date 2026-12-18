"""Tests de la configuration vocale : patience par niveau, vitesse de la voix, assemblage."""

import pytest

from app.config import Settings
from app.voice.config import (
    TurnPatience,
    VoiceSettings,
    build_call_config,
    parse_level,
    patience_for_level,
    speech_speed_for_level,
)

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


@pytest.mark.parametrize(
    ("level", "expected"), [("A2", "A2"), ("b1.2", "B1"), (" C1.1 ", "C1"), ("C2", "C2")]
)
def test_parse_level(level: str, expected: str) -> None:
    assert parse_level(level) == expected


@pytest.mark.parametrize("level", ["", "D1", "B3", "B1.3", "B1-1"])
def test_parse_level_rejects_invalid(level: str) -> None:
    with pytest.raises(ValueError):
        parse_level(level)


def test_patience_matches_brief() -> None:
    # Le brief demande environ 1,5 s en A2 et 0,6 s en C1.
    assert patience_for_level("A2").max_silence_secs == pytest.approx(1.5)
    assert patience_for_level("C1").max_silence_secs == pytest.approx(0.6)


def test_patience_accepts_sub_levels() -> None:
    assert patience_for_level("A2.1") == patience_for_level("A2") == patience_for_level("A2.2")


def test_patience_decreases_with_level() -> None:
    values = [patience_for_level(level) for level in LEVELS]
    for lower, higher in zip(values, values[1:], strict=False):
        assert higher.max_silence_secs <= lower.max_silence_secs
        assert higher.vad_stop_secs <= lower.vad_stop_secs


def test_vad_silence_never_exceeds_max_silence() -> None:
    for level in LEVELS:
        for scale in (0.5, 1.0, 2.0):
            p = patience_for_level(level, scale)
            assert 0 < p.vad_stop_secs <= p.max_silence_secs


def test_patience_scale() -> None:
    assert patience_for_level("A2", 2.0) == TurnPatience(
        vad_stop_secs=0.7, max_silence_secs=3.0, hesitation_secs=5.2
    )
    with pytest.raises(ValueError):
        patience_for_level("A2", 0)


def test_speech_speed_slower_for_beginners() -> None:
    assert speech_speed_for_level("A1.1") < speech_speed_for_level("B2") == 1.0


def test_voice_settings_defaults_and_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATICAME_VOICE_TTS_ENGINE", "piper")
    monkeypatch.setenv("PLATICAME_VOICE_WHISPER_DEVICE", "cpu")
    voice = VoiceSettings(_env_file=None)
    assert voice.tts_engine == "piper"
    assert voice.whisper_device == "cpu"
    assert voice.kokoro_lang == "es-419"  # espagnol d'Amérique latine


def test_build_call_config_uses_tutor_model_from_settings() -> None:
    settings = Settings(_env_file=None, model_tutor="gemma3:12b", ollama_url="http://x:1/")
    voice = VoiceSettings(_env_file=None)
    config = build_call_config("A2.1", "PROMPT", voice=voice, settings=settings)
    assert config.tutor_model == "gemma3:12b"
    assert config.ollama_base_url == "http://x:1"
    assert config.patience == patience_for_level("A2")
    assert config.tts_speed == speech_speed_for_level("A2")
    assert config.system_prompt == "PROMPT"


def test_build_call_config_voice_override_wins() -> None:
    settings = Settings(_env_file=None, model_tutor="gemma3:12b")
    voice = VoiceSettings(_env_file=None, tutor_model="qwen3:14b", patience_scale=1.5)
    config = build_call_config("C1", "P", voice=voice, settings=settings)
    assert config.tutor_model == "qwen3:14b"
    assert config.patience.max_silence_secs == pytest.approx(0.9)


def test_hesitation_patience_is_longer_and_decreases_with_level() -> None:
    values = [patience_for_level(level) for level in LEVELS]
    for p in values:
        assert p.hesitation_secs >= p.max_silence_secs
    for lower, higher in zip(values, values[1:], strict=False):
        assert higher.hesitation_secs <= lower.hesitation_secs
    assert patience_for_level("A2").hesitation_secs == pytest.approx(2.6)


def test_call_config_carries_name_and_topic() -> None:
    config = build_call_config(
        "B1", "P", voice=VoiceSettings(), settings=Settings(), student_name="Léa", topic="viajes"
    )
    assert (config.student_name, config.topic) == ("Léa", "viajes")
