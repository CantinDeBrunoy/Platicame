"""Tests du modèle de carte : création, exclusion de variante_espana, JSON, fuseaux."""

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.shared.types import CorrectorError, ErrorCategory, VocabItem
from app.srs import SrsCard, answer, new_error_card, new_vocab_card
from tests.srs.conftest import NOW, error_card, error_item, vocab_card


def test_new_error_card_is_due_now_with_content():
    card = error_card()
    assert card.kind == "error"
    assert card.category is ErrorCategory.SER_ESTAR
    assert card.content.wrong == "soy cansado"
    assert card.content.correct == "estoy cansado"
    assert card.content.explanation_fr.startswith("« cansado »")
    assert card.due == NOW
    assert card.created_at == NOW
    assert card.state == "learning"
    assert (card.reps, card.lapses, card.occurrences) == (0, 0, 1)
    assert card.target == "estoy cansado"


def test_new_error_card_accepts_corrector_output():
    error = CorrectorError(
        original="gracias para todo",
        correction="gracias por todo",
        explanationFr="Remerciement : por.",
        category=ErrorCategory.POR_PARA,
        severity=2,
        beyondLevel=False,
    )
    card = new_error_card(error, NOW)
    assert card is not None
    assert card.content.explanation_fr == "Remerciement : por."
    assert card.category is ErrorCategory.POR_PARA


def test_variante_espana_creates_no_card():
    item = error_item(ErrorCategory.VARIANTE_ESPANA, "el ordenador", "la computadora")
    assert new_error_card(item, NOW) is None


def test_variante_espana_card_is_rejected_when_loaded():
    data = json.loads(error_card().to_json())
    data["content"]["category"] = "variante_espana"
    with pytest.raises(ValidationError):
        SrsCard.from_json(json.dumps(data))


def test_new_vocab_card():
    card = vocab_card()
    assert card.kind == "vocab"
    assert card.category is None
    assert card.target == "agotado"
    assert card.due == NOW


@pytest.mark.parametrize("factory", [error_card, vocab_card])
def test_json_round_trip_new_card(factory):
    card = factory()
    restored = SrsCard.from_json(card.to_json())
    assert restored == card
    assert restored.to_json() == card.to_json()


def test_json_round_trip_after_reviews_keeps_fsrs_state():
    card = error_card()
    card = answer(card, True, NOW)
    card = answer(card, True, card.due)
    card = card.model_copy(update={"id": "42"})
    restored = SrsCard.from_json(card.to_json())
    assert restored == card
    assert restored.stability == card.stability
    assert restored.difficulty == card.difficulty
    assert restored.due == card.due and restored.due.tzinfo is not None
    # La suite de la planification est identique après l'aller-retour.
    assert answer(restored, True, restored.due) == answer(card, True, card.due)


def test_json_round_trip_vocab_with_audio_url():
    item = VocabItem(word="plata", translation_fr="argent", example="No tengo plata.",
                     audio_url="/audio/plata.mp3")
    card = new_vocab_card(item, NOW)
    data = json.loads(card.to_json())
    assert data["content"]["item"]["audioUrl"] == "/audio/plata.mp3"
    assert SrsCard.from_json(card.to_json()) == card


def test_json_is_plain_and_versioned():
    data = json.loads(error_card().to_json())
    assert data["version"] == 1
    assert data["content"]["kind"] == "error"
    assert data["due"] == "2026-12-01T09:00:00Z"


def test_from_json_rejects_unknown_fields():
    data = json.loads(vocab_card().to_json())
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        SrsCard.from_json(json.dumps(data))


def test_naive_datetime_is_refused():
    with pytest.raises(ValueError):
        new_vocab_card(VocabItem(word="a", translation_fr="b", example="c"), datetime(2026, 1, 1))
    data = json.loads(vocab_card().to_json())
    data["due"] = "2026-12-01T09:00:00"
    with pytest.raises(ValidationError):
        SrsCard.from_json(json.dumps(data))


def test_other_timezones_are_converted_to_utc():
    bogota = timezone(timedelta(hours=-5))
    local = datetime(2026, 12, 1, 4, 0, tzinfo=bogota)  # = 09:00 UTC
    card = vocab_card(now=local)
    assert card.due == NOW
    assert card.due.utcoffset() == timedelta(0)
    data = json.loads(card.to_json())
    data["due"] = "2026-12-01T10:00:00+01:00"
    assert SrsCard.from_json(json.dumps(data)).due == NOW


def test_key_identifies_same_error_or_word():
    a = error_card(correction="Estoy  cansado.")
    b = error_card(correction="estoy cansado")
    c = error_card(category=ErrorCategory.CONCORDANCIA, correction="estoy cansado")
    assert a.key == b.key == "error:ser_estar:estoy cansado"
    assert c.key != a.key
    assert vocab_card("¡Agotado!").key == vocab_card("agotado").key == "vocab:agotado"


def test_card_dates_are_utc_objects():
    card = vocab_card()
    assert card.due.tzinfo == UTC


# -- Validation du JSON chargé (card_state corrompu) ------------------------------


def _reviewed_card_data() -> dict:
    """JSON d'une carte passée en état review."""
    card = error_card()
    at = NOW
    for _ in range(3):
        card = answer(card, True, at)
        at = card.due
    assert card.state == "review"
    return json.loads(card.to_json())


def test_unknown_version_is_refused():
    data = json.loads(vocab_card().to_json())
    data["version"] = 2
    with pytest.raises(ValidationError, match="version"):
        SrsCard.from_json(json.dumps(data))


@pytest.mark.parametrize(
    "changes",
    [
        {"stability": None},  # review sans stabilité
        {"stability": None, "difficulty": None},  # review sans état FSRS
        {"difficulty": None},  # stabilité sans difficulté
        {"step": -5},
        {"state": "relearning", "step": None},
        {"step": 0},  # step renseigné en review
        {"stability": -1},
        {"stability": 0},
        {"difficulty": 0.5},
        {"difficulty": 11},
    ],
)
def test_inconsistent_fsrs_state_is_refused_at_load(changes):
    data = _reviewed_card_data()
    data.update(changes)
    with pytest.raises(ValidationError):
        SrsCard.from_json(json.dumps(data))


def test_learning_card_with_negative_step_is_refused():
    data = json.loads(vocab_card().to_json())
    data["step"] = -1
    with pytest.raises(ValidationError):
        SrsCard.from_json(json.dumps(data))


def test_valid_states_still_load():
    SrsCard.from_json(json.dumps(_reviewed_card_data()))
    fresh = json.loads(vocab_card().to_json())
    assert (fresh["state"], fresh["stability"], fresh["step"]) == ("learning", None, 0)
    SrsCard.from_json(json.dumps(fresh))
