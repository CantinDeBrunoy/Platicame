"""Bout en bout sans voix : examen simulé complet → ExamReport valide via grade_exam (T04)."""

import pytest

from app.exam.report import ABANDONED_EXAM_FR, grade_exam_result
from app.llm.ollama import FakeLLM
from app.shared.types import ExamReport
from tests.exam.helpers import ScriptedJudge, make_session, run_exam

SKILLS = ["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"]
SECTIONS = ["charla", "comprension", "gramatica", "rol", "opinion"]


def evaluator_output(grade: float = 13.0, level: str = "B1.1") -> dict:
    return {
        "competencias": [
            {"skill": s, "nota20": grade, "nivel": level, "justificacion": "…",
             "datos_insuficientes": False}
            for s in SKILLS
        ],  # fmt: skip
        "comentario_fr": "Bon examen.",
        "top_errores": [],
        "vocabulario_nuevo": [],
        "mision_cumplida": None,
        "secciones": [{"id": s, "nota20": grade, "comentario_fr": "…"} for s in SECTIONS],
        "techo_gramatical": level,
        "puntos_fuertes_fr": ["a"],
        "puntos_debiles_fr": ["b"],
        "plan_estudio_fr": ["c"],
    }


def student(session, n: int) -> str:
    answers = {
        "comprension": ["Fue con su abuelo.", "Porque las rosas estaban caras.",
                        "Se sintió muy feliz.", "Me gustó la historia, es bonita."],
    }.get(session.section)  # fmt: skip
    if answers:
        done = len(session.result().comprehension_answers)
        return answers[min(done, len(answers) - 1)]
    return ("El fin de semana pasado fui a la playa con mis amigos, comimos pescado y "
            "después caminamos por el centro de la ciudad hasta muy tarde.")  # fmt: skip


async def test_full_placement_exam_produces_valid_report() -> None:
    session, _ = make_session(judge=ScriptedJudge(["por_encima", "por_encima", "al_nivel"]))
    await run_exam(session, student)
    result = await session.finish(1205)
    assert result.completed
    assert result.comprehension_hits == (3, 3)
    evaluator = FakeLLM([evaluator_output(13.0, "B1.1")])
    report = await grade_exam_result(
        evaluator, result, session_id="exam-1", date="2026-12-18", model="qwen3:14b"
    )
    assert isinstance(report, ExamReport)
    ExamReport.model_validate(report.model_dump())  # JSON du contrat d'API
    assert report.exam_type == "placement" and report.mode == "exam"
    assert report.passed is None
    assert report.result_level == "B1.1"
    assert report.target_level == result.estimated_level
    assert [s.id for s in report.sections] == SECTIONS
    assert len(report.transcript) == len(result.lines)
    assert report.duration_sec == 1200
    prompt = evaluator.calls[0]["messages"][0]["content"]
    assert '"aciertos_comprension": "3/3"' in prompt
    for section in SECTIONS:
        assert f"=== SECCIÓN: {section} ===" in prompt


async def test_level_up_exam_passed_and_abandoned() -> None:
    config = dict(exam_type="level_up", target_level="B2.1", current_level="B1.2")
    session, _ = make_session(**config)
    await run_exam(session, student)
    result = await session.finish(1300)
    report = await grade_exam_result(FakeLLM([evaluator_output(13.0, "B2.1")]), result,
                                     session_id="e2", date="2026-12-18")  # fmt: skip
    assert report.passed is True and report.result_level == "B2.1"

    # Même examen, mais l'élève raccroche pendant le jeu de rôle : jamais réussi.
    abandoned, _ = make_session(**config)
    await abandoned.start(0)
    t = 0
    while abandoned.section != "rol":
        t += 30
        await abandoned.on_student_turn(student(abandoned, 0), t)
    partial = await abandoned.finish(t + 10)
    assert not partial.completed and partial.sections_reached[-1] == "rol"
    report = await grade_exam_result(FakeLLM([evaluator_output(17.0, "B2.2")]), partial,
                                     session_id="e3", date="2026-12-18")  # fmt: skip
    assert report.passed is False
    assert report.result_level == "B1.2"
    assert report.teacher_comment_fr.startswith(ABANDONED_EXAM_FR)


async def test_abandoned_placement_is_capped_at_staircase_estimate() -> None:
    session, _ = make_session(judge=ScriptedJudge("al_nivel"))
    await session.start(0)
    for t in (30, 60, 90):
        await session.on_student_turn(student(session, 0), t)
    await session.settle()
    result = await session.finish(100)
    assert result.estimated_level == "A2.1"
    report = await grade_exam_result(FakeLLM([evaluator_output(15.0, "B2.1")]), result,
                                     session_id="e4", date="2026-12-18")  # fmt: skip
    assert report.result_level == "A2.1"
    assert report.teacher_comment_fr.startswith(ABANDONED_EXAM_FR)


async def test_mute_student_report_is_incomplete() -> None:
    session, _ = make_session(llm=FakeLLM(["¿Me escuchas?"] * 600))
    await session.start(0)
    t = 0.0
    while not session.finished:
        t += 1
        await session.tick(t)
    result = await session.finish(t)
    report = await grade_exam_result(FakeLLM([evaluator_output(12.0, "B1.1")]), result,
                                     session_id="e5", date="2026-12-18")  # fmt: skip
    # T04 : moins de 40 mots de l'élève = examen incomplet ; le niveau ne dépasse pas celui de
    # l'escalier (descendu à A1.1 par les silences), même si l'évaluateur dit B1.1.
    assert report.teacher_comment_fr.startswith("Examen incomplet")
    assert result.estimated_level == "A1.1"
    assert report.result_level == "A1.1"


@pytest.mark.parametrize("bad", ["", "B1"])
def test_report_target_level_must_be_a_sub_level(bad: str) -> None:
    from app.exam.session import ExamConfig

    with pytest.raises(ValueError):
        ExamConfig(exam_type="level_up", target_level=bad or None, current_level="B1.1")
