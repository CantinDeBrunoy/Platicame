"""Tests des plafonds de notes tirés des indicateurs (caps.py) et de leur application."""

import json
from pathlib import Path

import pytest

from app.grading.caps import (
    CAPS,
    ERRORS_PER_100_MAX,
    FRENCH_PERCENT_MAX,
    SHORT_TURN_RATIO,
    TURN_LENGTH_NORM,
    WPM_MIN,
    apply_caps,
    triggered_caps,
)
from app.grading.metrics import SessionMetrics, TimedLine, compute_metrics
from app.grading.reports import (
    CAPS_INTRO_FR,
    SessionInfo,
    build_exam_report,
    build_session_report,
    comment_with_caps,
    final_grades,
)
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


def french_error(i: int = 1, turn: int = 1) -> ErrorItem:
    return ErrorItem(
        id=f"f{i}",
        original="petit",
        correction="pequeño",
        explanation_fr="…",
        category=ErrorCategory.USO_FRANCES,
        severity=2,
        turn_index=turn,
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
    # Un seul mot manquant ne plafonne personne (plafond « un trou » à 13 supprimé).
    assert caps_for(metrics(ayudas_pedidas=1)) == {}
    assert caps_for(metrics(), errors=[french_error()]) == {}
    two = caps_for(metrics(ayudas_pedidas=1, turnos_ayuda=[3]), errors=[french_error(turn=5)])
    assert two == {"vocab_gaps": 10}
    assert caps_for(metrics(ayudas_pedidas=2))["vocab_gaps"] == 10


def test_vocab_gaps_deduplicated_by_turn() -> None:
    # « legumes… ¿cómo se dice légumes? » : aide ET mot français dans la même réplique.
    same_turn = metrics(ayudas_pedidas=1, turnos_ayuda=[1])
    assert caps_for(same_turn, errors=[french_error(1, turn=1), french_error(2, turn=1)]) == {}
    # Un appui sur le bouton d'aide (sans index de réplique) compte en plus.
    with_button = metrics(ayudas_pedidas=2, turnos_ayuda=[1])
    assert caps_for(with_button, errors=[french_error(turn=1)]) == {"vocab_gaps": 10}


def test_vocab_caps_do_not_need_a_level() -> None:
    assert caps_for(metrics(ayudas_pedidas=2), level=None)["vocab_gaps"] == 10


# --- compréhension et interaction ----------------------------------------------------------


@pytest.mark.parametrize("level", ["A1", "A1.2", "A2", "A2.1"])
def test_one_repeat_caps_listening_up_to_a2_1(level: str) -> None:
    assert caps_for(metrics(repeticiones_pedidas=0), level) == {}
    assert caps_for(metrics(repeticiones_pedidas=1), level) == {"listening_repeat": 11}


@pytest.mark.parametrize("level", ["A2.2", "B1", "B1.1", "B2.1", "C1", None])
def test_one_repeat_is_allowed_above_a2_1_and_at_placement(level: str | None) -> None:
    assert caps_for(metrics(repeticiones_pedidas=1), level) == {}
    two = caps_for(metrics(repeticiones_pedidas=2), level)
    assert two["listening_repeat"] == 11 and two["interaction_repeat"] == 11


def test_interaction_short_turns_with_help_bounds() -> None:
    norm = TURN_LENGTH_NORM["A2"]  # 18 mots
    clearly_short = SHORT_TURN_RATIO * norm  # 15,3 mots

    def short_help(length: float, helps: int) -> bool:
        m = metrics(longitud_media_enunciado=length, ayudas_pedidas=helps)
        return "interaction_short_help" in caps_for(m, "A2.2")

    # Un peu court (a2_plus : 17,5 mots) avec UNE aide : pas de plafond.
    assert not short_help(norm - 0.5, 1)
    assert not short_help(clearly_short, 1)
    # Nettement court avec une aide, ou un peu court avec deux aides : plafond.
    assert short_help(clearly_short - 0.1, 1)
    assert short_help(norm - 0.1, 2)
    # À la norme, ou sans aide : jamais.
    assert not short_help(norm, 3)
    assert not short_help(clearly_short - 0.1, 0)
    # Visé B2 (norme 28) : 25 mots et deux aides plafonnent, une seule non.
    b2_two = metrics(longitud_media_enunciado=25, ayudas_pedidas=2)
    assert "interaction_short_help" in caps_for(b2_two, level="B2")
    b2_one = metrics(longitud_media_enunciado=25, ayudas_pedidas=1)
    assert "interaction_short_help" not in caps_for(b2_one, level="B2")


def test_repeats_do_not_count_as_help_for_short_turns() -> None:
    # Une aide + une répétition ne font pas « deux aides » : seules les aides comptent.
    m = metrics(longitud_media_enunciado=17.5, ayudas_pedidas=1, repeticiones_pedidas=1)
    assert caps_for(m, "A2.2") == {}
    m = metrics(longitud_media_enunciado=17.5, repeticiones_pedidas=3)
    assert "interaction_short_help" not in caps_for(m, "A2.2")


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
    caps = [c for c in CAPS if c.id in {"interaction_repeat", "interaction_short_help"}]
    low = apply_caps(8.0, caps, insufficient=False)
    assert low.final_grade == 8.0 and not low.capped and low.caps == ()
    mid = apply_caps(10.5, caps, insufficient=False)
    assert mid.final_grade == 10.0 and mid.capped
    assert [c.cap_id for c in mid.caps] == ["interaction_short_help"]  # 11 ne baisse pas 10,5
    high = apply_caps(15.0, caps, insufficient=False)
    assert high.final_grade == 10.0  # le plus bas l'emporte
    assert {c.cap_id for c in high.caps} == {"interaction_repeat", "interaction_short_help"}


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
    assert grades["listening"] == 14.0  # une seule répétition : permise au placement
    assert grades["grammar"] == 14.0 and grades["fluency"] == 14.0  # dépendent du niveau
    two_repeats = weak_a2().model_copy(update={"repeticiones_pedidas": 2})
    report = build_exam_report(
        info, "placement", "A1.1", output(14.0, exam=True), two_repeats, [], [french_error()]
    )
    assert {s.skill: s.grade20 for s in report.skills}["listening"] == 11.0


def test_level_up_exam_caps_use_the_target_level() -> None:
    info = SessionInfo("x", "2026-12-18", "exam", 1200, "B2.1")
    m = metrics(errores_por_100_palabras={"total": 3.5})  # > 3 (B2), < 4 (B1)
    report = build_exam_report(info, "level_up", "B1.2", output(14.0, exam=True), m, [], [])
    assert {s.skill: s.grade20 for s in report.skills}["grammar"] == 10.0


# --- bons élèves réalistes (transcriptions a2_plus et b1 du jeu d'éval) ------------------------

DATASET = Path(__file__).resolve().parents[2] / "evals" / "evaluador"


def realistic(name: str, edit: str, *, button: int = 0) -> tuple[SessionMetrics, list, str]:
    """Indicateurs réels d'une transcription, après une modification d'un bon élève.

    `edit` : « help » (demande un mot dans une réplique), « repeat » (fait répéter une fois),
    « no_entiendo » (« no entiendo por qué… » dans une réplique), « button » (bouton d'aide),
    « help_and_repeat » (une aide dans une réplique, une répétition dans la suivante).
    """
    doc = json.loads((DATASET / f"{name}.json").read_text(encoding="utf-8"))
    rows = doc["transcripcion"]
    user_rows = [i for i, r in enumerate(rows) if r["speaker"] == "user"]
    i = user_rows[1]
    if edit == "help":
        rows[i]["text"] += " ¿Cómo se dice « gare » en español? Ah sí, la estación."
    elif edit == "repeat":
        rows[i]["text"] = "Perdón, ¿puedes repetir? " + rows[i]["text"]
    elif edit == "no_entiendo":
        rows[i]["text"] += " No entiendo por qué la gente conduce tan rápido aquí."
    elif edit == "help_and_repeat":
        # Deux répliques courtes de plus, chacune suivie de la réponse du prof, insérées avant
        # la 3e puis la 2e réponse de l'élève (de la fin vers le début, pour garder les index).
        for at, ask, answer in (
            (user_rows[2], "Perdón, ¿puedes repetir?", rows[user_rows[2] - 1]["text"]),
            (user_rows[1], "Eh... ¿cómo se dice « gare »?", "Se dice «estación»."),
        ):
            t = rows[at - 1]["end"]
            rows[at:at] = [
                {"speaker": "user", "text": ask, "start": t + 1.0, "end": t + 4.0,
                 "confianza": 0.8},
                {"speaker": "teacher", "text": answer, "start": t + 4.5, "end": t + 6.0},
            ]  # fmt: skip
    lines = [
        TimedLine(
            speaker=r["speaker"], text=r["text"], start=r.get("start"), end=r.get("end"),
            confidence=r.get("confianza"),
        )
        for r in rows
    ]  # fmt: skip
    errors = [ErrorItem.model_validate(e) for e in doc.get("errores", [])]
    return compute_metrics(lines, errors, help_requests=button), errors, doc["nivel_objetivo"]


@pytest.mark.parametrize("name", ["a2_plus", "b1"])
@pytest.mark.parametrize("edit", ["help", "repeat", "no_entiendo", "button"])
def test_realistic_good_learner_asking_once_is_never_capped(name: str, edit: str) -> None:
    m, errors, level = realistic(name, edit, button=1 if edit == "button" else 0)
    if edit == "no_entiendo":
        assert m.repeticiones_pedidas == 0
    elif edit == "repeat":
        assert m.repeticiones_pedidas == 1
    else:
        assert m.ayudas_pedidas == 1
    assert triggered_caps(m, tuple(errors), level) == {}
    g = final_grades(output(15.0), m, errors=errors, level=level)
    assert g.grades == {s: 15.0 for s in SKILLS} and g.cap_reasons_fr() == []


def test_realistic_a2_plus_with_one_help_and_one_repeat_is_never_capped() -> None:
    m, errors, level = realistic("a2_plus", "help_and_repeat")
    assert (m.ayudas_pedidas, m.repeticiones_pedidas) == (1, 1)
    # 200 mots sur 13 répliques : 15,4 mots, sous la norme A2 (18) mais au-dessus de 85 %.
    assert SHORT_TURN_RATIO * TURN_LENGTH_NORM["A2"] < m.longitud_media_enunciado < 18
    assert triggered_caps(m, tuple(errors), level) == {}
    g = final_grades(output(15.0), m, errors=errors, level=level)
    assert g.grades == {s: 15.0 for s in SKILLS}


# --- commentaire du bulletin -------------------------------------------------------------------


def test_comment_shows_cap_reasons_and_drops_praise_of_capped_skill() -> None:
    out = output(14.0).model_copy(
        update={
            "comentario_fr": "Bravo, ton vocabulaire est riche. Ta prononciation est claire. "
            "Continue comme ça !"
        }
    )
    m = metrics(ayudas_pedidas=2)  # deux trous lexicaux → vocabulaire ≤ 10
    g = final_grades(out, m, level="A2.2")
    comment = comment_with_caps(out.comentario_fr, g)
    assert "vocabulaire est riche" not in comment
    assert "Ta prononciation est claire." in comment and "Continue comme ça !" in comment
    assert comment.endswith(f"{CAPS_INTRO_FR} {g.cap_reasons_fr()[0]}")


def test_comment_unchanged_without_effective_cap() -> None:
    g = final_grades(output(9.0), metrics(ayudas_pedidas=2), level="A2.2")  # 9 < plafond 10
    assert comment_with_caps(" Bravo pour ton vocabulaire. ", g) == "Bravo pour ton vocabulaire."


def test_session_and_exam_reports_carry_cap_reasons() -> None:
    out = output(14.0, exam=True).model_copy(
        update={
            "comentario_fr": "Ton vocabulaire est très bon.",
            "puntos_fuertes_fr": ["Vocabulaire riche", "Bonne prononciation"],
        }
    )
    m = metrics(ayudas_pedidas=2)
    info = SessionInfo("x", "2026-12-18", "exam", 1200, "B1.1")
    exam = build_exam_report(info, "level_up", "A2.2", out, m, [], [])
    assert CAPS_INTRO_FR in exam.teacher_comment_fr
    assert "très bon" not in exam.teacher_comment_fr
    assert exam.strengths_fr == ["Bonne prononciation"]
    free = SessionInfo("y", "2026-12-18", "free", 600, "B1.1")
    session = build_session_report(free, out, m, [], [])
    assert CAPS_INTRO_FR in session.teacher_comment_fr
