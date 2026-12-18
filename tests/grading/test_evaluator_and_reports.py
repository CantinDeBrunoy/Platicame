"""Tests de l'appel de l'évaluateur (FakeLLM) et de l'assemblage des bilans."""

import json

import pytest

from app.config import Settings
from app.grading.evaluator import (
    EvaluationContext,
    EvaluatorError,
    PeriodContext,
    build_messages,
    build_period_messages,
    check_output,
    evaluate_period,
    evaluate_session,
    format_history,
    format_transcript,
)
from app.grading.metrics import TimedLine, compute_metrics
from app.grading.reports import (
    SessionInfo,
    build_exam_report,
    build_period_report,
    build_session_report,
    build_transcript,
    final_grades,
    period_averages,
    pick_top_errors,
    xp_for_session,
)
from app.grading.scoring import SKILLS
from app.grading.service import grade_exam, grade_session
from app.llm.ollama import FakeLLM
from app.shared.types import (
    ErrorCategory,
    ErrorItem,
    EvaluatorOutput,
    EvaluatorPeriodOutput,
    ExamReport,
    SessionReport,
)

SETTINGS = Settings(model_evaluator="eval-model")

LINES = [
    TimedLine(speaker="teacher", text="¿Qué hiciste ayer?"),
    TimedLine(
        speaker="user",
        text="Ayer yo soy muy cansado porque trabajé mucho en la oficina con mis colegas "
        "y después fui al supermercado para comprar comida para la semana entera.",
    ),
    TimedLine(speaker="teacher", text="¿Y qué compraste?"),
    TimedLine(
        speaker="user",
        text="Compré frutas, verduras y un poco de carne. También quiero que mi hermana "
        "viene a cenar el sábado porque es su cumpleaños y vamos a celebrar juntos.",
    ),
]
ERRORS = [
    ErrorItem(
        id="e1",
        original="yo soy muy cansado",
        correction="estaba muy cansado",
        explanation_fr="État passager : estar.",
        category=ErrorCategory.SER_ESTAR,
        severity=2,
        turn_index=1,
    ),
    ErrorItem(
        id="e2",
        original="quiero que mi hermana viene",
        correction="quiero que mi hermana venga",
        explanation_fr="Après « querer que » : subjonctif.",
        category=ErrorCategory.SUBJUNTIVO,
        severity=2,
        turn_index=3,
    ),
    ErrorItem(
        id="e3",
        original="ordenador",
        correction="computadora",
        explanation_fr="Mot d'Espagne.",
        category=ErrorCategory.VARIANTE_ESPANA,
        severity=1,
        turn_index=3,
    ),
]
SECTIONS = ["charla", "comprension", "gramatica", "rol"]


def output_json(
    grade: float = 12.5,
    level: str = "B1.1",
    *,
    exam: bool = False,
    overrides: dict | None = None,
    insufficient: bool = False,
) -> dict:
    data = {
        "competencias": [
            {
                "skill": s,
                "nota20": (overrides or {}).get(s, grade),
                "nivel": level,
                "justificacion": "…",
                "datos_insuficientes": insufficient,
            }
            for s in SKILLS
        ],
        "comentario_fr": "Tu as raconté ta journée avec « trabajé » et « fui ».",
        "top_errores": ["e2", "e1"],
        "vocabulario_nuevo": [
            {"palabra": "el súper", "traduccion_fr": "le supermarché", "ejemplo": "Voy al súper."},
            {"palabra": "El súper", "traduccion_fr": "doublon", "ejemplo": "…"},
        ],
        "mision_cumplida": True,
    }
    if exam:
        data |= {
            "secciones": [
                {"id": sid, "nota20": 12.3, "comentario_fr": "…"}
                for sid in ["charla", "comprension", "gramatica", "rol", "opinion"]
            ],
            "techo_gramatical": "B1.1",
            "puntos_fuertes_fr": ["a", "b"],
            "puntos_debiles_fr": ["c", "d"],
            "plan_estudio_fr": ["1", "2", "3"],
        }
    return data


def ctx(**kw) -> EvaluationContext:
    base = {
        "session_type": "conversacion",
        "target_level": "B1.1",
        "current_level": "B1.1",
        "transcript": LINES,
        "errors": ERRORS,
        "metrics": compute_metrics(LINES, ERRORS),
        "history": [],
        "mission": "Utiliser deux verbes au passé",
    }
    base.update(kw)
    return EvaluationContext(**base)


INFO = SessionInfo(
    session_id="s1",
    date="2026-12-17T20:00:00+01:00",
    mode="free",
    duration_sec=600,
    target_level="B1.1",
    mission_text="Utiliser deux verbes au passé",
)


# --- prompt ---------------------------------------------------------------------------------


def test_build_messages_fills_every_variable() -> None:
    messages = build_messages(ctx())
    system = messages[0]["content"]
    assert messages[0]["role"] == "system" and messages[1]["role"] == "user"
    assert "{{" not in system
    assert "TIPO DE SESIÓN: conversacion" in system
    assert "[1] Alumno: Ayer yo soy muy cansado" in system
    assert '"id": "e1"' in system
    assert '"palabras_usuario"' in system
    assert "Utiliser deux verbes au passé" in system
    assert "ES UN EXAMEN" not in system


def test_build_messages_exam_adds_block_and_sections() -> None:
    lines = [*LINES, TimedLine(speaker="user", text="Creo que sí.")]
    sections = ["charla", "charla", "comprension", "comprension", "opinion"]
    system = build_messages(
        ctx(session_type="examen_placement", transcript=lines, sections=sections)
    )[0]["content"]
    assert "ES UN EXAMEN" in system
    assert system.count("=== SECCIÓN:") == 3


def test_format_history() -> None:
    assert "sin historial" in format_history([])
    history = [{s: 10.0 for s in SKILLS}, {s: 12.0 for s in SKILLS}]
    assert '"grammar": 11.0' in format_history(history)
    assert "sobre 2 sesiones" in format_history(history)


def test_format_transcript_numbers_lines() -> None:
    text = format_transcript(LINES)
    assert text.splitlines()[0] == "[0] Profe: ¿Qué hiciste ayer?"


# --- appel et validation -------------------------------------------------------------------


async def test_evaluate_session_uses_schema_model_and_low_temperature() -> None:
    llm = FakeLLM([output_json()])
    out = await evaluate_session(llm, ctx(), settings=SETTINGS)
    assert isinstance(out, EvaluatorOutput)
    call = llm.calls[0]
    assert call["model"] == "eval-model"
    assert call["options"]["temperature"] == 0.1
    assert call["options"]["num_ctx"] >= 8192
    assert call["output_model"] is EvaluatorOutput


async def test_think_is_disabled_for_qwen3_only() -> None:
    llm = FakeLLM([output_json(), output_json(), output_json()])
    await evaluate_session(llm, ctx(), model="qwen3:14b")
    await evaluate_session(llm, ctx(), model="gemma3:12b")
    await evaluate_session(llm, ctx(), model="qwen3:14b", think=True)
    assert [c["think"] for c in llm.calls] == [False, None, True]


async def test_retry_once_on_duplicate_skills() -> None:
    bad = output_json()
    bad["competencias"][5]["skill"] = "grammar"  # interaction manquante, grammar en double
    llm = FakeLLM([bad, output_json()])
    out = await evaluate_session(llm, ctx(), settings=SETTINGS)
    assert sorted(c.skill for c in out.competencias) == sorted(SKILLS)
    assert len(llm.calls) == 2
    # La nouvelle tentative explique le problème au modèle.
    assert "distintas" in llm.calls[1]["messages"][-1]["content"]


async def test_retry_once_on_invalid_json() -> None:
    llm = FakeLLM(["{pas du json", output_json()])
    await evaluate_session(llm, ctx(), settings=SETTINGS)
    assert len(llm.calls) == 2


async def test_gives_up_after_second_failure() -> None:
    bad = output_json()
    bad["competencias"] = bad["competencias"][:5]
    llm = FakeLLM([bad, bad, output_json()])
    with pytest.raises(EvaluatorError):
        await evaluate_session(llm, ctx(), settings=SETTINGS)
    assert len(llm.calls) == 2


async def test_exam_requires_the_five_sections() -> None:
    no_sections = output_json()
    llm = FakeLLM([no_sections, output_json(exam=True)])
    out = await evaluate_session(llm, ctx(session_type="examen_level_up"), settings=SETTINGS)
    assert out.secciones is not None and len(out.secciones) == 5
    assert len(llm.calls) == 2


def test_check_output_accepts_valid() -> None:
    assert check_output(EvaluatorOutput.model_validate(output_json()), exam=False) == []
    assert check_output(EvaluatorOutput.model_validate(output_json(exam=True)), exam=True) == []


# --- notes finales --------------------------------------------------------------------------


def test_final_grades_rounds_to_half_points() -> None:
    out = EvaluatorOutput.model_validate(output_json(overrides={"grammar": 11.3}))
    metrics = compute_metrics(LINES, ERRORS)
    assert not metrics.datos_insuficientes
    g = final_grades(out, metrics)
    assert g.grades["grammar"] == 11.5
    assert g.average == pytest.approx(0.2 * 11.5 + 0.8 * 12.5)


def test_insufficient_data_uses_history_mean() -> None:
    short = [TimedLine(speaker="user", text="Hola, sí, bien.")]
    metrics = compute_metrics(short, [])
    assert metrics.datos_insuficientes
    out = EvaluatorOutput.model_validate(output_json(grade=5))
    history = [{s: 12.0 for s in SKILLS}, {s: 13.0 for s in SKILLS}]
    g = final_grades(out, metrics, history)
    assert all(g.insufficient.values())
    assert set(g.grades.values()) == {12.5}  # moyenne 12,5 au lieu de 5


def test_insufficient_data_without_history_keeps_llm_grade() -> None:
    metrics = compute_metrics([TimedLine(speaker="user", text="Hola.")], [])
    g = final_grades(EvaluatorOutput.model_validate(output_json(grade=9)), metrics)
    assert set(g.grades.values()) == {9.0}


def test_flagged_skill_only_uses_its_history() -> None:
    data = output_json(grade=14)
    data["competencias"][0]["datos_insuficientes"] = True  # listening
    data["competencias"][0]["nota20"] = 4
    metrics = compute_metrics(LINES, ERRORS)
    g = final_grades(EvaluatorOutput.model_validate(data), metrics, [{s: 11 for s in SKILLS}])
    assert g.grades["listening"] == 11.0
    assert g.grades["grammar"] == 14.0


# --- erreurs, transcription ----------------------------------------------------------------


def test_pick_top_errors_keeps_llm_choice_and_fills() -> None:
    assert [e.id for e in pick_top_errors(["e2", "inconnu", "e2"], ERRORS)] == ["e2", "e1"]
    # Sans choix : les plus graves ; jamais variante_espana.
    assert [e.id for e in pick_top_errors([], ERRORS)] == ["e1", "e2"]
    assert pick_top_errors(["e3"], ERRORS) == pick_top_errors([], ERRORS)


def test_build_transcript_links_errors() -> None:
    lines = build_transcript(LINES, ERRORS)
    assert lines[1].error_ids == ["e1"]
    assert lines[3].error_ids == ["e2", "e3"]
    assert lines[0].error_ids == []


def test_xp() -> None:
    assert xp_for_session(600, 12.0) == 110
    assert xp_for_session(59, 8.0) == 0


# --- bilans --------------------------------------------------------------------------------


def test_build_session_report_matches_contract() -> None:
    out = EvaluatorOutput.model_validate(output_json(overrides={"grammar": 10}))
    metrics = compute_metrics(LINES, ERRORS)
    history = [{s: 12.0 for s in SKILLS}]
    report = build_session_report(INFO, out, metrics, LINES, ERRORS, history)
    assert isinstance(report, SessionReport)
    assert [s.skill for s in report.skills] == list(SKILLS)
    by_skill = {s.skill: s for s in report.skills}
    assert by_skill["grammar"].trend == "down"
    assert by_skill["fluency"].level == "B1"
    assert report.grade20 == pytest.approx(0.2 * 10 + 0.8 * 12.5)
    assert [e.id for e in report.top_errors] == ["e2", "e1"]
    assert len(report.all_errors) == 3
    assert [v.word for v in report.new_vocab] == ["el súper"]
    assert report.mission is not None and report.mission.done
    # Sérialisable selon le contrat (camelCase).
    data = json.loads(report.model_dump_json())
    assert "teacherCommentFr" in data and "xpGained" in data


def test_build_session_report_without_mission() -> None:
    info = SessionInfo("s2", "2026-12-17", "free", 300, "B1.1")
    out = EvaluatorOutput.model_validate(output_json() | {"mision_cumplida": None})
    report = build_session_report(info, out, compute_metrics(LINES, []), LINES, [])
    assert report.mission is None
    assert "mission" not in json.loads(report.model_dump_json())


def exam_info(target: str) -> SessionInfo:
    return SessionInfo("x1", "2026-12-17", "exam", 1200, target)


def test_placement_report_level_from_skill_levels() -> None:
    data = output_json(exam=True, level="B1.2")
    out = EvaluatorOutput.model_validate(data)
    report = build_exam_report(
        exam_info("B1.1"), "placement", "A1.1", out, compute_metrics(LINES, ERRORS), LINES, ERRORS
    )
    assert isinstance(report, ExamReport)
    assert report.result_level == "B1.2"
    assert report.passed is None
    assert len(report.sections) == 5
    assert report.sections[0].grade20 == 12.5  # 12,3 → demi-point
    assert report.strengths_fr == ["a", "b"]


def test_level_up_exam_just_passed_and_failed() -> None:
    metrics = compute_metrics(LINES, ERRORS)
    just = EvaluatorOutput.model_validate(output_json(12, exam=True))
    passed = build_exam_report(exam_info("B2.1"), "level_up", "B1.2", just, metrics, LINES, ERRORS)
    assert passed.passed is True and passed.result_level == "B2.1"

    below = EvaluatorOutput.model_validate(output_json(12, exam=True, overrides={"grammar": 11.5}))
    failed = build_exam_report(exam_info("B2.1"), "level_up", "B1.2", below, metrics, LINES, ERRORS)
    assert failed.grade20 == 11.9
    assert failed.passed is False and failed.result_level == "B1.2"

    one_low = EvaluatorOutput.model_validate(
        output_json(14, exam=True, overrides={"pronunciation": 7.5})
    )
    low = build_exam_report(exam_info("B2.1"), "level_up", "B1.2", one_low, metrics, LINES, ERRORS)
    assert low.grade20 >= 12 and low.passed is False


# --- service de bout en bout (FakeLLM) ------------------------------------------------------


async def test_grade_session_end_to_end() -> None:
    llm = FakeLLM([output_json()])
    report = await grade_session(llm, INFO, LINES, ERRORS, current_level="B1.1", model="m")
    assert report.grade20 == 12.5


async def test_grade_exam_end_to_end() -> None:
    llm = FakeLLM([output_json(exam=True)])
    sections = ["charla", "charla", "gramatica", "opinion"]
    report = await grade_exam(
        llm,
        exam_info("B1.1"),
        "placement",
        LINES,
        sections,
        ERRORS,
        current_level="A1.1",
        comprehension_hits=(2, 3),
        model="m",
    )
    assert report.exam_type == "placement"
    assert '"aciertos_comprension": "2/3"' in llm.calls[0]["messages"][0]["content"]
    with pytest.raises(ValueError):
        await grade_exam(llm, exam_info("B1.1"), "placement", LINES, SECTIONS[:2], ERRORS,
                         current_level="A1.1", model="m")  # fmt: skip


# --- bulletin de période --------------------------------------------------------------------


def test_period_averages() -> None:
    sessions = [{s: 10.0 for s in SKILLS}, {s: 14.0 for s in SKILLS}]
    averages = period_averages(sessions)
    assert averages["grammar"] == 12.0
    assert averages["global"] == 12.0
    assert period_averages([]) == {}


async def test_period_mode() -> None:
    period_ctx = PeriodContext(
        period="la semana del 14 al 20 de diciembre",
        name="Cantin",
        averages={"grammar": 12.0},
        previous_averages=None,
        sessions=4,
        streak_days=3,
        persistent_errors=["ser_estar"],
        overcome_errors=["gustar"],
    )
    system = build_period_messages(period_ctx)[0]["content"]
    assert "{{" not in system and "Cantin" in system and "sin datos" in system
    llm = FakeLLM(
        [
            {"apreciacion_fr": "", "objetivo_fr": ""},
            {"apreciacion_fr": "Bonne semaine.", "objetivo_fr": "Le subjonctif."},
        ]
    )
    out = await evaluate_period(llm, period_ctx, settings=SETTINGS)
    assert out.objetivo_fr == "Le subjonctif."
    assert llm.calls[0]["options"]["temperature"] == 0.4

    sessions = [{s: 13.0 for s in SKILLS}]
    previous = [{s: 11.0 for s in SKILLS}]
    report = build_period_report("semaine 51", sessions, previous, out)
    assert report.trends["global"] == "up"
    assert report.sessions == 1
    assert report.previous_averages is not None


async def test_period_mode_gives_up() -> None:
    llm = FakeLLM(["nope", "nope"])
    ctx_ = PeriodContext("mes", "Léa", {}, None, 0, 0, [], [])
    with pytest.raises(EvaluatorError):
        await evaluate_period(llm, ctx_, settings=SETTINGS)


def test_period_report_uses_output() -> None:
    out = EvaluatorPeriodOutput(apreciacion_fr=" A ", objetivo_fr=" B ")
    report = build_period_report("mes", [], [], out)
    assert report.appreciation_fr == "A" and report.previous_averages is None


# --- examens : jamais d'historique, examen incomplet jamais réussi (relecture T04) ----------


def test_level_up_exam_with_no_speech_never_uses_history_and_fails() -> None:
    # Reproduction du relecteur : « No sé. », LLM à 5/20 partout, historique à 15.
    lines = [
        TimedLine(speaker="teacher", text="¿Qué harías si tuvieras un mes de vacaciones?"),
        TimedLine(speaker="user", text="No sé."),
    ]
    metrics = compute_metrics(lines, [])
    assert metrics.datos_insuficientes
    out = EvaluatorOutput.model_validate(output_json(5, exam=True, insufficient=True))
    history = [{s: 15.0 for s in SKILLS}] * 5
    report = build_exam_report(
        exam_info("B2.1"), "level_up", "B1.2", out, metrics, lines, [], history
    )
    assert {s.grade20 for s in report.skills} == {5.0}
    assert report.grade20 == 5.0
    assert report.passed is False
    assert report.result_level == "B1.2"
    assert report.teacher_comment_fr.startswith("Examen incomplet")


def test_level_up_exam_with_one_insufficient_skill_is_not_passed() -> None:
    data = output_json(14, exam=True)
    data["competencias"][0]["datos_insuficientes"] = True  # listening
    out = EvaluatorOutput.model_validate(data)
    metrics = compute_metrics(LINES, ERRORS)
    assert not metrics.datos_insuficientes
    report = build_exam_report(
        exam_info("B2.1"), "level_up", "B1.2", out, metrics, LINES, ERRORS,
        [{s: 4.0 for s in SKILLS}],
    )  # fmt: skip
    assert report.grade20 == 14.0  # la note du LLM est gardée, pas la moyenne historique
    assert report.passed is False
    assert report.result_level == "B1.2"


def test_incomplete_placement_takes_the_lowest_skill_level() -> None:
    data = output_json(12, exam=True, level="B2.1", insufficient=True)
    data["competencias"][2]["nivel"] = "A2.2"
    out = EvaluatorOutput.model_validate(data)
    report = build_exam_report(
        exam_info("A1.1"), "placement", "A1.1", out, compute_metrics(LINES, ERRORS),
        LINES, ERRORS, [{s: 18.0 for s in SKILLS}],
    )  # fmt: skip
    assert report.passed is None
    assert report.result_level == "A2.2"
    assert {s.grade20 for s in report.skills} == {12.0}


def test_complete_exam_still_ignores_history_for_grades_but_keeps_trends() -> None:
    out = EvaluatorOutput.model_validate(output_json(13, exam=True))
    report = build_exam_report(
        exam_info("B2.1"), "level_up", "B1.2", out, compute_metrics(LINES, ERRORS),
        LINES, ERRORS, [{s: 10.0 for s in SKILLS}],
    )  # fmt: skip
    assert report.passed is True and report.result_level == "B2.1"
    assert all(s.trend == "up" for s in report.skills)


def test_pass_rule_uses_grades_rounded_to_half_points() -> None:
    # 7,75 → 8,0 : la compétence n'est pas « sous 8 », l'examen est réussi.
    out = EvaluatorOutput.model_validate(
        output_json(13, exam=True, overrides={"pronunciation": 7.75})
    )
    report = build_exam_report(
        exam_info("B2.1"), "level_up", "B1.2", out, compute_metrics(LINES, ERRORS), LINES, ERRORS
    )
    assert {s.skill: s.grade20 for s in report.skills}["pronunciation"] == 8.0
    assert report.passed is True
    # 7,7 → 7,5 : ratée.
    out = EvaluatorOutput.model_validate(
        output_json(13, exam=True, overrides={"pronunciation": 7.7})
    )
    report = build_exam_report(
        exam_info("B2.1"), "level_up", "B1.2", out, compute_metrics(LINES, ERRORS), LINES, ERRORS
    )
    assert report.passed is False
