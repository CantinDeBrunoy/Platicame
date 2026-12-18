"""Tests des chaînes {{errores_recurrentes}} et {{repasos}}."""

from app.shared.types import ErrorCategory
from app.srs import recurrent_errors, repasos
from app.srs.prompting import CATEGORY_LABELS_ES, NO_RECURRENT_ERRORS, NO_REVIEWS
from tests.srs.conftest import error_card, error_item, vocab_card


def test_recurrent_errors_from_mapping_sorted_by_frequency():
    stats = {"por_para": 3, ErrorCategory.SER_ESTAR: 7, "subjuntivo": 2, "gustar": 5}
    assert recurrent_errors(stats, top_n=2) == "ser/estar, verbos como gustar"
    assert recurrent_errors(stats) == "ser/estar, verbos como gustar, por/para"


def test_recurrent_errors_from_items():
    items = [error_item(ErrorCategory.POR_PARA)] * 2 + [error_item(ErrorCategory.SER_ESTAR)] * 3
    assert recurrent_errors(items) == "ser/estar, por/para"


def test_recurrent_errors_accepts_cards():
    cards = [error_card(ErrorCategory.GUSTAR)] * 2 + [vocab_card()] * 5
    assert recurrent_errors(cards) == "verbos como gustar"


def test_recurrent_errors_excludes_variante_espana_and_otro():
    stats = {"variante_espana": 50, "otro": 40, "articulos": 2}
    assert recurrent_errors(stats) == "artículos"


def test_recurrent_errors_requires_min_count():
    assert recurrent_errors({"ser_estar": 1}) == NO_RECURRENT_ERRORS
    assert recurrent_errors({"ser_estar": 1}, min_count=1) == "ser/estar"


def test_recurrent_errors_ties_follow_shared_category_order():
    stats = {"preposiciones": 3, "ser_estar": 3, "por_para": 3}
    assert recurrent_errors(stats) == "ser/estar, por/para, preposiciones"


def test_recurrent_errors_ignores_unknown_categories():
    assert recurrent_errors({"inventada": 9, "por_para": 2}) == "por/para"


def test_recurrent_errors_empty():
    assert recurrent_errors({}) == NO_RECURRENT_ERRORS
    assert recurrent_errors([]) == NO_RECURRENT_ERRORS
    assert recurrent_errors({"ser_estar": 5}, top_n=0) == NO_RECURRENT_ERRORS


def test_every_workable_category_has_a_label():
    expected = set(ErrorCategory) - {ErrorCategory.VARIANTE_ESPANA, ErrorCategory.OTRO}
    assert set(CATEGORY_LABELS_ES) == expected


def test_repasos_lists_targets():
    cards = [vocab_card("agotado"), error_card(correction="me di cuenta de que")]
    assert repasos(cards) == "«agotado», «me di cuenta de que»"


def test_repasos_deduplicates_and_handles_empty():
    assert repasos([vocab_card("plata"), vocab_card("plata")]) == "«plata»"
    assert repasos([]) == NO_REVIEWS


def test_recurrent_errors_counts_card_occurrences():
    # Une seule carte ser/estar commise 5 fois pèse plus que deux cartes por/para.
    ser_estar = error_card(ErrorCategory.SER_ESTAR).model_copy(update={"occurrences": 5})
    por_para = [error_card(ErrorCategory.POR_PARA, "por todo"),
                error_card(ErrorCategory.POR_PARA, "por eso")]
    assert recurrent_errors([*por_para, ser_estar]) == "ser/estar, por/para"
    # Une carte unique commise 2 fois atteint le seuil min_count=2.
    gustar = error_card(ErrorCategory.GUSTAR).model_copy(update={"occurrences": 2})
    assert recurrent_errors([gustar]) == "verbos como gustar"
