"""Tests des plafonds de notes tirés des indicateurs (caps.py) et de leur application."""

import pytest

from app.grading.caps import (
    CAPS,
    ERRORS_PER_100_MAX,
    FRENCH_PERCENT_MAX,
    TURN_LENGTH_NORM,
    WPM_MIN,
    apply_caps,
    triggered_caps,
)
from app.grading.metrics import SessionMetrics
from app.grading.reports import SessionInfo, build_exam_report, final_grades
from app.grading.scoring import SKILLS
from app.shared.types import ErrorCategory, ErrorItem, EvaluatorOutput


def metrics(**overrides) -> SessionMetrics:
    """Indicateurs d'un « bon » élève, qui ne déclenchent aucun plafond."""
    base = {
        "palabras_usuario": 300,
        "palabras_por_minuto": 140.0,
        "longitud_media_enunciado": 40.0,
        "diversidad_lexica": 0.85,
        "errores_por_100_palabras": {"total": 0.5},
        "tiempos_verbales_usados": ["presente"],
        "pausas_largas": 0,
        "porcentaje_frances": 0.0,
        "ayudas_pedidas": 0,
        "repeticiones_pedidas": 0,
        "confianza_media_whisper": 0.9,
        "datos_insuficientes": False,
    }
    base.update(overrides)
    return SessionMetrics(**base)


def french_error(i: int = 1) -> ErrorItem:
    return ErrorItem(
        id=f"f{i}",
        original="petit",
        correction="pequeño",
        explanation_fr="…",
        category=ErrorCategory.USO_FRANCES,
        severity=2,
        turn_index=1,
    )


def caps_for(m: SessionMetrics, level: str | None = "A2", errors=()) -> dict[str, float]:
    """{id du plafond: note max} des plafonds déclenchés."""
    return {
        c.id: c.max_grade for cs in triggered_caps(m, tuple(errors), level).values() for c in cs
    }


def test_table_is_readable_and_ids_unique() -> None:
    assert len({c.id for c in CAPS}) == len(CAPS)
    assert all(c.skill in SKILLS and 0 < c.max_grade < 20 and c.reason_fr for c in CAPS)
    for table in (WPM_MIN, TURN_LENGTH_NORM, ERRORS_PER_100_MAX):
        assert set(table) == {"A1", "A2", "B1", "B2", "C1", "C2"}


def test_good_learner_triggers_nothing_at_any_level() -> None:
    for level in ["A1", "A2", "B1", "B2", "C1", "C2", None]:
        assert caps_for(metrics(), level) == {}


# --- vocabulaire ----------------------------------------------------------------------------


def test_vocab_french_threshold() -> None:
    assert "vocab_french" not in caps_for(metrics(porcentaje_frances=FRENCH_PERCENT_MAX - 0.1))
    assert caps_for(metrics(porcentaje_frances=FRENCH_PERCENT_MAX))["vocab_french"] == 10


def test_vocab_gaps_count_help_and_french_words() -> None:
    assert caps_for(metrics()) == {}
    one_help = caps_for(metrics(ayudas_pedidas=1))
    assert one_help == {"vocab_one_gap": 13}
    one_french = caps_for(metrics(), errors=[french_error()])
    assert one_french == {"vocab_one_gap": 13}
    two = caps_for(metrics(ayudas_pedidas=1), errors=[french_error()])
    assert two["vocab_gaps"] == 10 and "vocab_one_gap" not in two
    assert caps_for(metrics(ayudas_pedidas=2))["vocab_gaps"] == 10


def test_vocab_caps_do_not_need_a_level() -> None:
    assert caps_for(metrics(ayudas_pedidas=2), level=None)["vocab_gaps"] == 10


# --- compréhension et interaction ----------------------------------------------------------


def test_listening_and_interaction_repeat_thresholds() -> None:
    assert caps_for(metrics(repeticiones_pedidas=0)) == {}
    one = caps_for(metrics(repeticiones_pedidas=1))
    assert one == {"listening_repeat": 11}
    two = caps_for(metrics(repeticiones_pedidas=2))
    assert two["listening_repeat"] == 11 and two["interaction_repeat"] == 11


def test_interaction_short_turns_with_help_bounds() -> None:
    norm = TURN_LENGTH_NORM["A2"]
    short_help = metrics(longitud_media_enunciado=norm - 0.1, ayudas_pedidas=1)
    assert caps_for(short_help)["interaction_short_help"] == 10
    at_norm = metrics(longitud_media_enunciado=norm, ayudas_pedidas=1)
    assert "interaction_short_help" not in caps_for(at_norm)
    short_no_help = metrics(longitud_media_enunciado=norm - 0.1)
    assert caps_for(short_no_help) == {}
    # Même longueur, mais visé B2 : la norme est plus haute.
    assert "interaction_short_help" in caps_for(
        metrics(longitud_media_enunciado=25, repeticiones_pedidas=1), level="B2"
    )


def test_interaction_minimal_turns_bounds() -> None:
    limit = 0.6 * TURN_LENGTH_NORM["A2"]  # 10,8 mots
    assert caps_for(metrics(longitud_media_enunciado=limit - 0.1)) == {"interaction_minimal": 10}
    assert caps_for(metrics(longitud_media_enunciado=limit)) == {}


# --- grammaire et aisance --------------------------------------------------------------------


@pytest.mark.parametrize("level", ["A2", "B1", "B2"])
def test_grammar_errors_threshold_per_level(level: str) -> None:
    limit = ERRORS_PER_100_MAX[level]
    assert caps_for(metrics(errores_por_100_palabras={"total": limit}), level) == {}
    over = caps_for(metrics(errores_por_100_palabras={"total": limit + 0.01}), level)
    assert over == {"grammar_errors": 10}


def test_grammar_cap_ignores_missing_total() -> None:
    assert caps_for(metrics(errores_por_100_palabras={})) == {}


def test_fluency_wpm_bounds() -> None:
    norm = WPM_MIN["A2"]
    assert caps_for(metrics(palabras_por_minuto=norm - 0.1)) == {"fluency_wpm": 10}
    assert caps_for(metrics(palabras_por_minuto=norm)) == {}
    assert caps_for(metrics(palabras_por_minuto=None)) == {}  # pas d'horodatage


def test_level_dependent_caps_skipped_without_level() -> None:
    weak = metrics(
        palabras_por_minuto=30.0,
        longitud_media_enunciado=5.0,
        errores_por_100_palabras={"total": 9.0},
    )
    assert set(caps_for(weak, level="A2")) == {
        "fluency_wpm",
        "interaction_minimal",
        "grammar_errors",
    }
    assert caps_for(weak, level=None) == {}


# --- application -----------------------------------------------------------------------------


def test_apply_caps_never_raises_and_keeps_only_effective_reasons() -> None:
    caps = [c for c in CAPS if c.id in {"vocab_gaps", "vocab_one_gap"}]
    low = apply_caps(8.0, caps, insufficient=False)
    assert low.final_grade == 8.0 and not low.capped and low.caps == ()
    mid = apply_caps(12.0, caps, insufficient=False)
    assert mid.final_grade == 10.0 and mid.capped
    assert [c.cap_id for c in mid.caps] == ["vocab_gaps"]  # 13 ne baisse pas 12
    high = apply_caps(15.0, caps, insufficient=False)
    assert high.final_grade == 10.0  # le plus bas l'emporte
    assert {c.cap_id for c in high.caps} == {"vocab_gaps", "vocab_one_gap"}


def test_apply_caps_skipped_when_data_insufficient() -> None:
    caps = [c for c in CAPS if c.id == "vocab_gaps"]
    out = apply_caps(15.0, caps, insufficient=True)
    assert out.final_grade == 15.0 and out.caps == ()


def output(grade: float = 14.0, insufficient: bool = False, exam: bool = False) -> EvaluatorOutput:
    data = {
        "competencias": [
            {
                "skill": s,
                "nota20": grade,
                "nivel": "A2.1",
                "justificacion": "…",
                "datos_insuficientes": insufficient,
            }
            for s in SKILLS
        ],
        "comentario_fr": "…",
        "top_errores": [],
        "vocabulario_nuevo": [],
        "mision_cumplida": None,
    }
    if exam:
        data["secciones"] = [
            {"id": i, "nota20": grade, "comentario_fr": "…"}
            for i in ["charla", "comprension", "gramatica", "rol", "opinion"]
        ]
    return EvaluatorOutput.model_validate(data)


def weak_a2() -> SessionMetrics:
    return metrics(
        palabras_usuario=150,
        palabras_por_minuto=52.0,
        longitud_media_enunciado=14.0,
        errores_por_100_palabras={"total": 6.5},
        ayudas_pedidas=1,
        repeticiones_pedidas=1,
    )


def test_final_grades_applies_caps_before_the_average() -> None:
    g = final_grades(output(12.0), weak_a2(), errors=[french_error()], level="A2.1")
    assert g.llm_grades == {s: 12.0 for s in SKILLS}
    assert g.grades == {
        "listening": 11.0,
        "fluency": 10.0,
        "grammar": 10.0,
        "vocabulary": 10.0,
        "pronunciation": 12.0,
        "interaction": 10.0,
    }
    # 0,2 × (11 + 10 + 10) + 0,15 × (10 + 10) + 0,1 × 12
    assert g.average == pytest.approx(10.4)
    assert g.adjustments["pronunciation"].caps == ()
    assert "Tu as eu besoin qu'on te répète une question." in g.cap_reasons_fr()


def test_final_grades_without_level_or_errors_is_unchanged_for_good_learner() -> None:
    g = final_grades(output(15.0), metrics())
    assert g.grades == {s: 15.0 for s in SKILLS}
    assert g.cap_reasons_fr() == []


def test_final_grades_no_caps_when_session_has_insufficient_data() -> None:
    m = weak_a2().model_copy(update={"palabras_usuario": 30, "datos_insuficientes": True})
    g = final_grades(output(14.0), m, errors=[french_error()], level="A2.1")
    assert g.grades == {s: 14.0 for s in SKILLS}


def test_placement_exam_skips_level_caps_but_keeps_vocab_caps() -> None:
    info = SessionInfo("x", "2026-12-18", "exam", 1200, "A1.1")
    report = build_exam_report(
        info, "placement", "A1.1", output(14.0, exam=True), weak_a2(), [], [french_error()]
    )
    grades = {s.skill: s.grade20 for s in report.skills}
    assert grades["vocabulary"] == 10.0  # aide + mot français : indépendant du niveau
    assert grades["listening"] == 11.0  # demande de répétition
    assert grades["grammar"] == 14.0 and grades["fluency"] == 14.0  # dépendent du niveau


def test_level_up_exam_caps_use_the_target_level() -> None:
    info = SessionInfo("x", "2026-12-18", "exam", 1200, "B2.1")
    m = metrics(errores_por_100_palabras={"total": 3.5})  # > 3 (B2), < 4 (B1)
    report = build_exam_report(info, "level_up", "B1.2", output(14.0, exam=True), m, [], [])
    assert {s.skill: s.grade20 for s in report.skills}["grammar"] == 10.0
