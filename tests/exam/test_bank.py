"""Test de format de la banque de compréhension (data/comprension/)."""

import random

import pytest

from app.exam.bank import (
    BANK_LEVELS,
    MAX_WORDS,
    MIN_STEM_LETTERS,
    MIN_WORDS,
    WHOLE_WORD,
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
                word = stem.removeprefix(WHOLE_WORD)
                assert word == "".join(normalize(word)), f"radical non normalisé : {stem}"
                if not stem.startswith(WHOLE_WORD):
                    assert len(stem) >= MIN_STEM_LETTERS, f"radical trop court : {stem}"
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


# Réponses qui ne disent rien de l'histoire : elles ne doivent jamais compter.
NON_ANSWERS = ["No sé.", "No entiendo nada.", "No recuerdo la historia.", "No me acuerdo.",
               "¿Puedes repetir?", "No sé, la verdad, no me acuerdo de nada.",
               "Perdón, no entendí la pregunta. ¿Puede repetir, por favor?",
               "No comprendo.", "No comprendí.", "Muy bien, gracias.", "No me gusta."]  # fmt: skip


@pytest.mark.parametrize("story", ALL_STORIES, ids=lambda s: s.id)
@pytest.mark.parametrize("answer", NON_ANSWERS)
def test_non_answers_never_count(story, answer: str) -> None:
    assert not any(is_correct(answer, q) for q in story.preguntas)


@pytest.mark.parametrize(
    ("story_id", "index", "answer"),
    [
        ("b2_huerta", 1, "No entiendo nada."),
        ("b1_finca", 2, "No recuerdo la historia."),
        ("b2_surf", 2, "Creo que la vida es así."),
        ("a1_autobus", 1, "Llegó en la noche."),  # « noche » n'est pas « no »
        ("a1_autobus", 1, "Normalmente llega."),
        ("a1_autobus", 0, "Busca a su amiga."),  # « busca » n'est pas « bus »
        ("b1_finca", 0, "Hace mucho tiempo."),  # « tiempo » n'est pas « tío »
        ("a2_mercado", 1, "Porque fueron en carro."),  # « carro » n'est pas « caro »
        ("a2_hotel", 2, "Bueno, no sé."),
    ],
)
def test_too_general_keys_are_gone(story_id: str, index: int, answer: str) -> None:
    assert not is_correct(answer, find_story(story_id).preguntas[index])


@pytest.mark.parametrize(
    ("story_id", "index", "answer"),
    [
        ("a1_autobus", 1, "El autobús no vino."),
        ("a1_autobus", 1, "El autobús se retrasó."),
        ("c1_caleta", 2, "Que son tercos."),
        ("a2_mercado", 1, "Porque eran carísimas."),
        ("a2_mercado", 1, "Porque costaban mucho."),
        ("a2_hotel", 2, "Que es bueno."),
        ("a2_hotel", 2, "Le dan las gracias porque encontró las maletas."),
        ("a1_autobus", 2, "Para darle las gracias."),
        ("a2_mercado", 2, "Le gustaron mucho."),
        ("c1_editorial", 0, "Un grupo grande quiere comprar la editorial."),
        ("c1_editorial", 0, "Una oferta de compra."),
    ],
)
def test_plausible_answers_are_counted(story_id: str, index: int, answer: str) -> None:
    assert is_correct(answer, find_story(story_id).preguntas[index])


def test_whole_word_stems() -> None:
    q = Question(tipo="secuencia", pregunta="¿Qué pasa?", respuesta="No llega.",
                 claves=[["=no", "lleg"]])  # fmt: skip
    assert is_correct("No llegó el autobús", q)
    assert not is_correct("Llegó por la noche", q)
    assert is_correct("En el autobús, no, porque no llegaba", q)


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
