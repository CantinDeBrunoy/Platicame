"""Tests du garde-fou « une seule question par tour »."""

import pytest

from app.exam.textguard import QuestionGuard, one_question


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("¿Y qué haces en tu tiempo libre?", "¿Y qué haces en tu tiempo libre?"),
        ("De Lyon, ¿eh? ¿Y a qué te dedicas?", "De Lyon. ¿Y a qué te dedicas?"),
        ("No te preocupes, ¿de acuerdo? ¿Cómo te llamas?", "No te preocupes. ¿Cómo te llamas?"),
        ("¡Qué bien! ¿Teatro? ¿En qué obras participas?", "¡Qué bien! ¿En qué obras participas?"),
        ("¿Vives en París? ¿A qué te dedicas?", "¿Vives en París?"),
        ("¿Prefieres la ciudad? Cuéntame. Y dime por qué.", "¿Prefieres la ciudad?"),
        ("Muy bien, gracias. Entiendo.", "Muy bien, gracias. Entiendo."),
        ("¿Qué harías si tuvieras más tiempo?", "¿Qué harías si tuvieras más tiempo?"),
        ("", ""),
    ],
)
def test_one_question(raw: str, expected: str) -> None:
    assert one_question(raw) == expected


def test_guard_works_on_streamed_chunks() -> None:
    guard = QuestionGuard()
    out: list[str] = []
    for chunk in ["Mucho gus", "to. De Lyon, ¿ver", "dad? ¿A qué te ", "dedicas? ¿Y tú", "?"]:
        out += guard.feed(chunk)
    out += guard.flush()
    assert out == ["Mucho gusto.", "De Lyon.", "¿A qué te dedicas?"]
    assert guard.dropped == ["¿Y tú?"]


@pytest.mark.parametrize(
    ("raw", "student", "expected"),
    [
        # Relance courte, seule question du tour : gardée (cas du jeu de rôle a2 de v4).
        ("De acuerdo. Un jugo de naranja y un pan dulce. ¿Algo más?", "Quiero un jugo.",
         "De acuerdo. Un jugo de naranja y un pan dulce. ¿Algo más?"),
        ("Entiendo. ¿Por qué?", "Prefiero la ciudad.", "Entiendo. ¿Por qué?"),
        ("¿Qué pasó?", "Tuve un problema.", "¿Qué pasó?"),
        # Relance courte suivie d'une vraie question : retirée, la phrase du milieu est dite.
        ("¿En serio? Qué interesante. ¿Y por qué te gusta tanto?", "Hago teatro.",
         "Qué interesante. ¿Y por qué te gusta tanto?"),
        ("¿Disculpa? ¿Podría repetir su pregunta, por favor?", "¿Cuánto cuesta?",
         "¿Podría repetir su pregunta, por favor?"),
        # Relance courte suivie d'une phrase : Profe finit sur sa question.
        ("¿Por qué? Cuéntame un poco.", "Me gusta.", "¿Por qué?"),
        # Écho des mots de l'élève : retiré, même seul.
        ("¿Teatro? Eso suena muy interesante.", "Me gusta el teatro.",
         "Eso suena muy interesante."),
        ("Muy bien. ¿El fútbol?", "Juego al fútbol.", "Muy bien."),
    ],
)
def test_short_question_kept_when_alone_and_not_an_echo(
    raw: str, student: str, expected: str
) -> None:
    assert one_question(raw, student) == expected


def test_short_question_is_held_in_stream_until_the_turn_ends() -> None:
    guard = QuestionGuard("Quiero un jugo.")
    assert guard.feed("Muy bien. ¿Algo ") == ["Muy bien."]
    assert guard.feed("más? Te escucho. ") == []  # retenue : une vraie question peut suivre
    assert guard.flush() == ["¿Algo más?"]
    assert guard.dropped == ["Te escucho."]
