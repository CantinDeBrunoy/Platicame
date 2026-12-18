"""Tests des filtres du correcteur (LanguageTool, normalisation, recherche des fragments)."""

import pytest

from app.corrector.filters import (
    filter_grammar,
    find_fragment,
    format_for_prompt,
    is_grammar_match,
    normalize,
    strip_accents,
)
from app.corrector.languagetool import LTMatch


def lt(text: str, fragment: str, category: str, issue: str = "", repl=(), rule="R") -> LTMatch:
    offset = text.index(fragment)
    return LTMatch(
        offset=offset,
        length=len(fragment),
        message="msg",
        rule_id=rule,
        category_id=category,
        issue_type=issue,
        replacements=tuple(repl),
    )


def test_strip_accents_keeps_enye() -> None:
    assert strip_accents("Está mañana, CANCIÓN, pingüino") == "Esta mañana, CANCION, pinguino"


def test_normalize() -> None:
    assert normalize("  ¿Estás   bien?, ¡Sí! ") == "estas bien si"


@pytest.mark.parametrize(
    ("fragment", "sentence", "expected"),
    [
        ("yo soy muy cansado", "Ayer yo soy muy cansado.", "yo soy muy cansado"),
        ("Soy muy cansado", "ayer soy muy cansado", "soy muy cansado"),  # majuscule
        ("está en la sala", "La reunión esta en la sala tres.", "esta en la sala"),  # accent
        ("gracias por todo", "¡Gracias, por todo!", "Gracias, por todo"),  # ponctuation
        ("mañana", "Nos vemos mañana.", "mañana"),
    ],
)
def test_find_fragment_found(fragment: str, sentence: str, expected: str) -> None:
    span = find_fragment(fragment, sentence)
    assert span is not None
    assert sentence[span[0] : span[1]] == expected


@pytest.mark.parametrize(
    ("fragment", "sentence"),
    [
        ("estaba muy cansado", "Ayer yo soy muy cansado."),  # inventé
        ("so", "Ayer yo soy muy cansado."),  # pas un mot entier
        ("manana", "Nos vemos mañana."),  # le ñ s'entend
        ("", "Hola"),
        ("...", "Hola"),
    ],
)
def test_find_fragment_not_found(fragment: str, sentence: str) -> None:
    assert find_fragment(fragment, sentence) is None


def test_grammar_categories_are_kept() -> None:
    text = "la gente son muy amables"
    match = lt(text, "amables", "AGREEMENT_VERBS", "inconsistency", ["amable"])
    assert is_grammar_match(match, text)
    assert is_grammar_match(lt(text, "la gente", "AGREEMENT_NOUNS", "grammar"), text)
    assert is_grammar_match(lt(text, "son", "GRAMMAR", "grammar", ["es"]), text)
    assert is_grammar_match(lt(text, "muy", "PREPOSITIONS", "grammar"), text)


@pytest.mark.parametrize(
    "category",
    ["TYPOS", "MISSPELLING", "DIACRITICS", "CASING", "PUNCTUATION", "TYPOGRAPHY", "STYLE",
     "CONFUSIONS", "REDUNDANCIES", "MULTITOKEN_SPELLING", ""],
)
def test_non_grammar_categories_are_dropped(category: str) -> None:
    text = "la gente son muy amables"
    assert not is_grammar_match(lt(text, "gente", category, "grammar", ["personas"]), text)


@pytest.mark.parametrize("issue", ["misspelling", "typographical", "whitespace"])
def test_written_issue_types_are_dropped(issue: str) -> None:
    text = "la gente son muy amables"
    assert not is_grammar_match(lt(text, "gente", "GRAMMAR", issue, ["personas"]), text)


def test_accent_only_suggestion_is_dropped() -> None:
    text = "mi casa esta cerca"
    match = lt(text, "esta", "GRAMMAR", "grammar", ["está", "Está"])
    assert not is_grammar_match(match, text)


def test_filter_grammar_and_format() -> None:
    text = "la gente son muy amables aqui"
    matches = [
        lt(text, "la", "CASING", "typographical", ["La"]),
        lt(text, "amables", "AGREEMENT_VERBS", "inconsistency", ["amable"]),
        lt(text, "aqui", "TYPOS", "misspelling", ["aquí"]),
    ]
    kept = filter_grammar(matches, text)
    assert [m.fragment(text) for m in kept] == ["amables"]
    assert format_for_prompt(kept, text) == "- «amables»: msg Sugerencia: «amable»"
    assert format_for_prompt([], text) == "(ninguna)"
