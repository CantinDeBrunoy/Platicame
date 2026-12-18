"""Tests du tampon audio d'un tour (point 1 : un tour = une intervention complète)."""

import pytest

# numpy vient du groupe `voice` : sans lui (venv `.[dev]` seul), on saute.
pytest.importorskip("numpy", reason="groupe de dépendances `voice` non installé")

import numpy as np  # noqa: E402

from app.voice.turn_audio import TurnAudio, voiced_seconds  # noqa: E402

RATE = 16000


def tone(secs: float, amplitude: int = 8000) -> np.ndarray:
    t = np.arange(int(RATE * secs)) / RATE
    return (amplitude * np.sin(2 * np.pi * 220 * t)).astype(np.int16)


def silence(secs: float) -> np.ndarray:
    return np.zeros(int(RATE * secs), np.int16)


def test_voiced_seconds_ignores_silence() -> None:
    pcm = np.concatenate([silence(0.3), tone(0.6), silence(0.5)])
    assert abs(voiced_seconds(pcm, RATE) - 0.6) <= 0.04
    assert voiced_seconds(silence(1.0), RATE) == 0.0
    assert voiced_seconds(np.zeros(0, np.int16), RATE) == 0.0


def test_segments_of_a_turn_are_transcribed_together() -> None:
    turn = TurnAudio()
    turn.add(tone(1.0))
    turn.window_text = "Me gusta mucho..."
    voiced = turn.add(tone(0.5))
    assert abs(voiced - 0.5) <= 0.04
    assert not turn.is_single_segment
    assert len(turn.window_audio()) == int(1.5 * RATE)
    assert turn.window_audio().dtype == np.float32
    turn.window_text = "Me gusta mucho... la comida mexicana."
    assert turn.text == "Me gusta mucho... la comida mexicana."


def test_long_turn_commits_text_and_restarts_window() -> None:
    turn = TurnAudio(max_window_secs=2.0)
    turn.add(tone(1.5))
    turn.window_text = "Primera parte."
    turn.add(tone(1.0))  # dépasserait la fenêtre
    assert turn.committed_text == "Primera parte."
    assert turn.window_text == ""
    assert len(turn.segments) == 1
    turn.window_text = "segunda parte."
    assert turn.text == "Primera parte. segunda parte."
    assert not turn.is_single_segment  # du texte est déjà figé


def test_drop_last_and_reset() -> None:
    turn = TurnAudio()
    turn.add(tone(0.4))
    assert turn.is_single_segment
    turn.drop_last()
    assert turn.segments == [] and len(turn.window_audio()) == 0
    turn.add(tone(0.4))
    turn.window_text = "Hola"
    generation = turn.generation
    turn.reset()
    assert turn.text == "" and turn.segments == []
    assert turn.generation == generation + 1
