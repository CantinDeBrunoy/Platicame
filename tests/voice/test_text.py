"""Tests du nettoyage des transcriptions de Whisper."""

import pytest

from app.voice.text import clean_transcript


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "...",
        "¿?",
        "Subtítulos realizados por la comunidad de Amara.org",
        " ¡Gracias por ver el video! ",
        "Suscríbete al canal",
    ],
)
def test_noise_and_hallucinations_are_dropped(text: str) -> None:
    assert clean_transcript(text) == ""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("  Ayer fui   al mercado. ", "Ayer fui al mercado."),
        ("Gracias por tu ayuda, profe.", "Gracias por tu ayuda, profe."),
        ("Sí.", "Sí."),
    ],
)
def test_real_speech_is_kept(text: str, expected: str) -> None:
    assert clean_transcript(text) == expected
