"""Tests du texte : transcriptions de Whisper, fin de tour, fantômes, texte du tuteur."""

import pytest

from app.voice.text import (
    UNCLEAR_MARKER,
    clean_transcript,
    is_ghost,
    looks_unfinished,
    spoken_text,
    strip_ghost_suffix,
    whisper_prompt,
)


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


# -- point 1 : fin de tour d'un apprenant -------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Me gusta mucho...",
        "Y...",
        "No trabajo, después…",
        "Mi semana fue",
        "Es para ayudar a",
        "Trabajo con tu",
        "Hago programas para",
        "Bueno, eh",
    ],
)
def test_unfinished_sentences(text: str) -> None:
    assert looks_unfinished(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Es buena, ¿y tú?",
        "Sí.",
        "Me gusta más.",
        "Hablo con tú",
        "¡Divertido!",
        "Trabajo en la informática.",
        "Cinco años",
    ],
)
def test_finished_sentences(text: str) -> None:
    assert not looks_unfinished(text)


def test_unclear_turn_waits_like_a_hesitation() -> None:
    assert looks_unfinished(UNCLEAR_MARKER)


# -- point 2 : segments fantômes ----------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "logprob", "voiced"),
    [
        ("¡Gracias!", -0.53, 0.5),  # souffle, mesuré sur large-v3-turbo
        ("¡Nos vemos!", -0.72, 0.4),  # « eh » isolé
        ("¡Ve?", -0.74, 0.6),  # « euh » français
        ("¿Qué tal?", -0.38, 0.1),  # clic, avec l'ancienne amorce
        ("", -0.1, 0.8),
        ("...", -0.1, 0.8),
    ],
)
def test_isolated_short_doubtful_segments_are_ghosts(text: str, logprob: float, voiced: float):
    assert is_ghost(text, logprob, voiced)


@pytest.mark.parametrize(
    ("text", "logprob", "voiced"),
    [
        ("¿Qué tal?", -0.16, 0.6),  # vraiment dit : Whisper est sûr de lui
        ("Sí, claro.", -0.25, 0.6),
        ("Me gusta mucho la comida mexicana.", -0.9, 2.5),  # long : jamais jeté
    ],
)
def test_real_short_speech_is_not_a_ghost(text: str, logprob: float, voiced: float) -> None:
    assert not is_ghost(text, logprob, voiced)


def test_prompt_copied_by_whisper_is_a_ghost() -> None:
    prompt = whisper_prompt("Cantin", "el trabajo")
    assert is_ghost("Conversación en español con un estudiante.", -0.2, 0.6, prompt)
    assert is_ghost("En español con un", -0.1, 0.6, prompt)  # 4 mots entiers à la suite
    # Avec assez de voix, ce n'est pas un fantôme, même si le texte ressemble à l'amorce.
    assert not is_ghost("Conversación en español con un estudiante.", -0.2, 1.5, prompt)


@pytest.mark.parametrize("text", ["No.", "Sí.", "Cantin.", "Tú.", "Es.", "Un.", "El trabajo."])
def test_short_answers_inside_the_prompt_words_are_kept(text: str) -> None:
    # Relecture : « no » est dans « español », « tu » dans « estudiante »… Ces réponses
    # étaient jetées en boucle (Profe redemandait sans fin).
    prompt = whisper_prompt("Cantin", "el trabajo")
    assert not is_ghost(text, -0.1, 0.4, prompt)
    assert not is_ghost(text, -0.1, 2.0, prompt)


def test_ghost_suffix_from_a_tiny_last_segment_is_removed() -> None:
    assert strip_ghost_suffix("Me gusta mucho.", "Me gusta mucho. ¡Gracias!", 0.3) == (
        "Me gusta mucho."
    )
    # Segment assez long : c'est vraiment dit.
    assert strip_ghost_suffix("Me gusta mucho.", "Me gusta mucho. Gracias.", 0.9) == (
        "Me gusta mucho. Gracias."
    )
    # Le dernier segment a changé le début : on garde la nouvelle transcription.
    assert strip_ghost_suffix("Me gusta", "Me gusta mucho.", 0.3) == "Me gusta mucho."


# -- point 3 : amorce de Whisper -----------------------------------------------------------


def test_whisper_prompt_is_neutral_and_personal() -> None:
    prompt = whisper_prompt("Cantin", "el trabajo.")
    assert prompt == "Conversación en español con un estudiante, Cantin. Tema: el trabajo."
    assert whisper_prompt() == "Conversación en español con un estudiante."
    # Pas de salutation ni de question : Whisper les recopiait sur un souffle.
    for word in ("Hola", "¿", "qué tal"):
        assert word not in prompt


# -- point 4 : texte du tuteur lu à voix haute ---------------------------------------------


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        ("¡Jaja! Ya veo, es muy divertido.", "Ya veo, es muy divertido."),
        ("Jajaja, qué risa.", "Qué risa."),
        ("Bueno, ja, ja, ja, claro.", "Bueno, claro."),
        ("Jeje, sí.", "Sí."),
        ("¡Ah, un *développeur*! ¡Qué bien! 😄", "¡Ah, un développeur! ¡Qué bien!"),
        ("Mmm, a ver.", "A ver."),
        ("¿Jala la puerta?", "¿Jala la puerta?"),
        ("Hola, Javi.", "Hola, Javi."),
        # 3e test humain : marqueurs du code recopiés par le tuteur et lus par la voix.
        ("[INAUDIBLE] Perdona, ¿qué me dijiste?", "Perdona, ¿qué me dijiste?"),
        (
            '[AYUDA] Ah, "crudas"... es como decir "sin cocinar".',
            'Ah, "crudas"... es como decir "sin cocinar".',
        ),
        ("[Silencio] ¿Sigues ahí?", "¿Sigues ahí?"),
        ("[AYUDA]: Ah, es «tener ganas».", "Ah, es «tener ganas»."),
        ("[ INAUDIBLE ] ¿Me lo repites?", "¿Me lo repites?"),
        ("[INAUDIBLE]. Perdona.", "Perdona."),
    ],
)
def test_spoken_text_drops_written_noises(text: str, spoken: str) -> None:
    assert spoken_text(text) == spoken
