"""Fabriques communes aux tests de la répétition espacée."""

from datetime import UTC, datetime

import pytest

from app.shared.types import ErrorCategory, ErrorItem, VocabItem
from app.srs import SrsCard, new_error_card, new_vocab_card

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def error_item(
    category: ErrorCategory = ErrorCategory.SER_ESTAR,
    original: str = "soy cansado",
    correction: str = "estoy cansado",
) -> ErrorItem:
    return ErrorItem(
        id="e1",
        original=original,
        correction=correction,
        explanation_fr="« cansado » est un état : on utilise estar.",
        category=category,
        severity=2,
        turn_index=3,
    )


def error_card(
    category: ErrorCategory = ErrorCategory.SER_ESTAR,
    correction: str = "estoy cansado",
    now: datetime = NOW,
) -> SrsCard:
    card = new_error_card(error_item(category=category, correction=correction), now)
    assert card is not None
    return card


def vocab_card(word: str = "agotado", now: datetime = NOW) -> SrsCard:
    item = VocabItem(word=word, translation_fr="épuisé", example="Estoy agotado.")
    return new_vocab_card(item, now)


@pytest.fixture
def now() -> datetime:
    return NOW
