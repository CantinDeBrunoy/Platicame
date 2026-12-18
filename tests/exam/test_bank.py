"""Test de format de la banque de compréhension (data/comprension/)."""

import random

import pytest

from app.exam.bank import (
    BANK_LEVELS,
    MAX_WORDS,
    MIN_WORDS,
    Question,
    bank_level,
    choose_story,
    find_story,
    is_correct,
    load_bank,
    normalize,
)

BANK = load_bank()
ALL_STORIES = [story for stories in BANK.values() for story in stories]
# Formes d'Espagne à éviter dans des textes en espagnol d'Amérique latine.
SPAIN_WORDS = {"vosotros", "vosotras", "vuestro", "vuestra", "ordenador", "coche", "movil",
               "zumo", "billete", "conducir", "coger"}  # fmt: skip


@pytest.mark.parametrize("level", BANK_LEVELS)
def test_at_least_two_stories_per_level(level: str) -> None:
    assert len(BANK[level]) >= 2
    assert all(story.nivel == level for story in BANK[level])


def test_ids_are_unique() -> None:
    ids = [s.id for s in ALL_STORIES]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("story", ALL_STORIES, ids=lambda s: s.id)
def test_story_format(story) -> None:
    assert MIN_WORDS <= story.word_count <= MAX_WORDS
    assert "{{" not in story.texto
    assert not SPAIN_WORDS & set(normalize(story.texto))
    types = [q.tipo for q in story.preguntas]
    assert types[0] == "literal"
    assert types[1] in ("secuencia", "causa")
    assert types[2] == "inferencia"
    for q in story.preguntas:
        assert q.pregunta.startswith("¿") or "¿" in q.pregunta
        assert q.pregunta.endswith("?")
        assert q.respuesta.strip()
        for alternative in q.claves:
            assert alternative, "alternative vide"
            for stem in alternative:
                assert stem == "".join(normalize(stem)), f"radical non normalisé : {stem}"
        # La réponse attendue doit elle-même être comptée juste.
        assert is_correct(q.respuesta, q), q.pregunta


@pytest.mark.parametrize("story", ALL_STORIES, ids=lambda s: s.id)
def test_literal_answer_is_in_the_text(story) -> None:
    literal = story.preguntas[0]
    assert is_correct(story.texto, literal)


def test_is_correct_needs_all_stems_of_one_alternative() -> None:
    q = Question(tipo="secuencia", pregunta="¿Qué pasa?", respuesta="No llega.",
                 claves=[["no", "lleg"], ["tarde"]])  # fmt: skip
    assert is_correct("El autobús no llegó", q)
    assert is_correct("Llegó TARDE", q)
    assert not is_correct("Llegó a la hora", q)
    assert not is_correct("", q)
    assert normalize("Niños, ¿qué tal?") == ["ninos", "que", "tal"]


def test_wrong_answers_are_not_counted() -> None:
    story = find_story("a2_mercado")
    assert is_correct("Fue con su abuelo", story.preguntas[0])
    assert not is_correct("Con su hermana", story.preguntas[0])
    assert not is_correct("No sé", story.preguntas[1])


def test_bank_level_and_choice() -> None:
    assert bank_level("B1.2") == "B1"
    assert bank_level("C2.1") == "C1"
    with pytest.raises(ValueError):
        bank_level("Z9")
    rng = random.Random(1)
    first = choose_story("A2.1", rng)
    other = choose_story("A2.2", rng, exclude=[first.id])
    assert first.nivel == other.nivel == "A2"
    assert other.id != first.id
    # Si tout a déjà été entendu, on retombe sur la banque entière.
    ids = [s.id for s in BANK["A2"]]
    assert choose_story("A2.1", rng, exclude=ids).id in ids
