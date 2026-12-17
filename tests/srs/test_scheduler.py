"""Tests de la planification FSRS, des révisions dues et du choix pour un appel."""

import logging
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.shared.types import ErrorCategory
from app.srs import (
    ErrorContent,
    Rating,
    SrsCard,
    answer,
    call_usage,
    due,
    pick_for_call,
    priority,
    record_occurrence,
    schedule,
)
from tests.srs.conftest import NOW, error_card, vocab_card

DAY = timedelta(days=1)


def learned(card: SrsCard, successes: int) -> SrsCard:
    """Enchaîne des « je savais » pile à l'échéance."""
    at = card.due
    for _ in range(successes):
        card = answer(card, True, at)
        at = card.due
    return card


# -- Planification -------------------------------------------------------------


def test_intervals_grow_after_successes():
    card = vocab_card()
    intervals = []
    for _ in range(6):
        reviewed_at = card.due
        card = answer(card, True, reviewed_at)
        intervals.append(card.due - reviewed_at)
    assert card.state == "review"
    # Une fois sortie de l'apprentissage, chaque intervalle est plus long que le précédent.
    review_intervals = intervals[1:]
    assert all(b > a for a, b in zip(review_intervals, review_intervals[1:], strict=False))
    assert review_intervals[0] >= DAY
    assert review_intervals[-1] > 30 * DAY
    assert card.reps == 6 and card.lapses == 0


def test_failure_brings_card_back_quickly():
    card = learned(vocab_card(), 5)
    assert card.state == "review"
    previous_interval = card.due - card.last_review
    assert previous_interval > 30 * DAY

    failed_at = card.due
    failed = answer(card, False, failed_at)
    assert failed.state == "relearning"
    assert failed.due - failed_at <= timedelta(hours=1)
    assert failed.lapses == 1
    # Après le réapprentissage, l'intervalle repart bien plus court qu'avant l'oubli.
    relearned = answer(failed, True, failed.due)
    assert relearned.due - failed.due < previous_interval / 2


def test_failure_on_new_card_stays_in_learning():
    failed = answer(error_card(), False, NOW)
    assert failed.state == "learning"
    assert failed.due - NOW <= timedelta(minutes=10)
    assert failed.lapses == 0  # pas un oubli : la carte n'était pas encore apprise


def test_schedule_does_not_mutate_input():
    card = vocab_card()
    before = card.to_json()
    schedule(card, Rating.GOOD, NOW)
    assert card.to_json() == before


def test_schedule_is_deterministic():
    card = learned(vocab_card(), 3)
    assert schedule(card, Rating.GOOD, card.due) == schedule(card, Rating.GOOD, card.due)


def test_easy_gives_longer_interval_than_hard():
    card = learned(vocab_card(), 3)
    at = card.due
    assert schedule(card, Rating.EASY, at).due > schedule(card, Rating.HARD, at).due


def test_schedule_accepts_any_timezone_and_stores_utc():
    card = learned(vocab_card(), 2)
    paris = timezone(timedelta(hours=1))
    at_utc = card.due + 3 * DAY
    at_paris = at_utc.astimezone(paris)
    from_paris = answer(card, True, at_paris)
    assert from_paris == answer(card, True, at_utc)
    assert from_paris.due.tzinfo == UTC
    assert from_paris.last_review == at_utc


def test_schedule_refuses_naive_datetime():
    with pytest.raises(ValueError):
        answer(vocab_card(), True, datetime(2026, 12, 1, 9, 0))


# -- Notation automatique pendant un appel ---------------------------------------


def test_call_usage_correct_counts_as_success():
    card = learned(error_card(), 2)
    assert call_usage(card, True, card.due) == answer(card, True, card.due)
    assert call_usage(card, True, card.due).occurrences == 1


def test_call_usage_incorrect_on_error_card_counts_occurrence():
    card = learned(error_card(), 3)
    reused_badly = call_usage(card, False, card.due)
    assert reused_badly.occurrences == 2
    assert reused_badly.lapses == 1
    assert reused_badly.due - card.due <= timedelta(hours=1)


def test_call_usage_incorrect_on_vocab_card_keeps_occurrences():
    card = learned(vocab_card(), 3)
    assert call_usage(card, False, card.due).occurrences == 1


# -- Révisions dues --------------------------------------------------------------


def test_due_filters_and_sorts_most_overdue_first():
    old = vocab_card("plata", now=NOW - 5 * DAY)
    recent = vocab_card("jugo", now=NOW - DAY)
    exactly_now = vocab_card("carro", now=NOW)
    future = learned(vocab_card("boleto"), 2)  # échéance dans plusieurs jours
    assert future.due > NOW
    result = due([future, recent, exactly_now, old], NOW)
    assert [c.target for c in result] == ["plata", "jugo", "carro"]


def test_due_compares_instants_across_timezones():
    card = vocab_card(now=NOW)
    tokyo = timezone(timedelta(hours=9))
    just_before = (NOW - timedelta(seconds=1)).astimezone(tokyo)
    assert due([card], just_before) == []
    assert due([card], NOW.astimezone(tokyo)) == [card]


def test_due_excludes_variante_espana_even_if_forced():
    # Une carte impossible à construire normalement (validation contournée).
    content = ErrorContent.model_construct(
        kind="error", category=ErrorCategory.VARIANTE_ESPANA,
        wrong="vale", correct="está bien", explanation_fr="",
    )
    forced = error_card().model_copy(update={"content": content})
    assert due([forced], NOW) == []
    assert pick_for_call([forced], NOW) == []


# -- Choix pour un appel ---------------------------------------------------------


def test_pick_for_call_empty_when_no_cards():
    assert pick_for_call([], NOW) == []


def test_pick_for_call_returns_at_most_three():
    cards = [vocab_card(f"palabra{i}", now=NOW - i * DAY) for i in range(6)]
    picked = pick_for_call(cards, NOW)
    assert len(picked) == 3
    assert len(pick_for_call(cards, NOW, max_items=10)) == 3
    assert len(pick_for_call(cards, NOW, max_items=1)) == 1


def test_pick_for_call_rejects_zero_items():
    with pytest.raises(ValueError):
        pick_for_call([vocab_card()], NOW, max_items=0)


def test_pick_for_call_prefers_most_overdue():
    cards = [vocab_card(f"w{i}", now=NOW - i * DAY) for i in range(5)]
    picked = pick_for_call(cards, NOW, max_items=2)
    assert [c.target for c in picked] == ["w4", "w3"]


def test_pick_for_call_overdue_is_relative_to_interval():
    # Prévue à ~2 jours et en retard de 4 jours, contre prévue à plus d'un mois et en
    # retard de 4 jours : la première est bien plus « oubliée ».
    short = learned(vocab_card("corto"), 2)
    long = learned(vocab_card("largo"), 5)
    now = max(short.due, long.due) + 4 * DAY

    def overdue_by_4_days(card: SrsCard) -> SrsCard:
        # Décale la dernière révision et l'échéance ensemble : l'intervalle prévu ne change pas.
        shift = now - 4 * DAY - card.due
        return card.model_copy(
            update={"due": card.due + shift, "last_review": card.last_review + shift}
        )

    short, long = overdue_by_4_days(short), overdue_by_4_days(long)
    assert long.due - long.last_review > 30 * DAY > 3 * DAY > short.due - short.last_review
    assert priority(short, now) > priority(long, now)
    assert pick_for_call([long, short], now, max_items=1) == [short]


def test_pick_for_call_prefers_frequent_errors():
    rare = error_card(ErrorCategory.POR_PARA, "por todo", now=NOW - DAY)
    frequent = error_card(ErrorCategory.SER_ESTAR, now=NOW).model_copy(
        update={"occurrences": 4}
    )
    assert pick_for_call([rare, frequent], NOW, max_items=1) == [frequent]


def test_pick_for_call_diversifies_categories():
    a = error_card(ErrorCategory.SER_ESTAR, "estoy cansado", now=NOW - 3 * DAY)
    b = error_card(ErrorCategory.SER_ESTAR, "está lejos", now=NOW - 2 * DAY)
    c = error_card(ErrorCategory.SUBJUNTIVO, "que vengas", now=NOW - DAY)
    assert pick_for_call([a, b, c], NOW, max_items=2) == [a, c]
    # S'il n'y a pas assez d'autres catégories, on complète quand même.
    assert pick_for_call([a, b], NOW, max_items=2) == [a, b]


def test_pick_for_call_with_nothing_due_takes_the_closest_card():
    soon = learned(vocab_card("pronto"), 2)
    later = learned(vocab_card("tarde"), 4)
    assert NOW < soon.due < later.due
    assert pick_for_call([later, soon], NOW) == [soon]


def test_pick_for_call_mixes_errors_and_vocab():
    cards = [
        error_card(ErrorCategory.SER_ESTAR, now=NOW - 2 * DAY),
        vocab_card("agotado", now=NOW - 2 * DAY),
        error_card(ErrorCategory.POR_PARA, "por todo", now=NOW - DAY),
    ]
    picked = pick_for_call(cards, NOW)
    assert {c.kind for c in picked} == {"error", "vocab"}
    assert len(picked) == 3


# -- Horloge en arrière et nouvelle détection ------------------------------------


def test_review_before_last_review_does_not_move_it_back(caplog):
    card = learned(vocab_card(), 3)
    earlier = card.last_review - 2 * DAY
    with caplog.at_level(logging.WARNING, logger="app.srs.scheduler"):
        reviewed = answer(card, True, earlier)
    assert "avant la dernière révision" in caplog.text
    assert reviewed.last_review == card.last_review
    assert reviewed == answer(card, True, card.last_review)


def test_review_after_last_review_logs_nothing(caplog):
    card = learned(vocab_card(), 2)
    with caplog.at_level(logging.WARNING, logger="app.srs.scheduler"):
        answer(card, True, card.due)
    assert caplog.text == ""


def test_record_occurrence_equals_failed_call_usage():
    card = learned(error_card(), 3)
    again = record_occurrence(card, card.due)
    assert again == call_usage(card, False, card.due)
    assert again.occurrences == 2
    assert again.due - card.due <= timedelta(hours=1)
