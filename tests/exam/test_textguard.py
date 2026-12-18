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
