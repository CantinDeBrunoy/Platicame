"""Point d'entrée du module : de la transcription au bilan, en un appel.

    report = await grade_session(
        llm, info, lines, errors, current_level="B1.1", history=history
    )

Étapes : indicateurs en code (metrics.py) → évaluateur LLM (evaluator.py) → notes finales,
moyenne, tendances et assemblage (reports.py).
"""

from collections.abc import Mapping, Sequence

from app.grading.evaluator import EvaluationContext, evaluate_session
from app.grading.metrics import TimedLine, compute_metrics
from app.grading.reports import SessionInfo, build_exam_report, build_session_report
from app.llm.ollama import LLMClient
from app.shared.types import ErrorItem, ExamReport, ExamSectionId, ExamType, SessionReport, SkillId


async def grade_session(
    llm: LLMClient,
    info: SessionInfo,
    lines: Sequence[TimedLine],
    errors: Sequence[ErrorItem],
    *,
    current_level: str,
    history: Sequence[Mapping[SkillId, float]] = (),
    help_requests: int = 0,
    model: str | None = None,
) -> SessionReport:
    """Bilan d'un appel normal."""
    metrics = compute_metrics(lines, errors, help_requests=help_requests)
    ctx = EvaluationContext(
        session_type="conversacion",
        target_level=info.target_level,
        current_level=current_level,
        transcript=lines,
        errors=errors,
        metrics=metrics,
        history=history,
        mission=info.mission_text,
    )
    output = await evaluate_session(llm, ctx, model=model)
    return build_session_report(info, output, metrics, lines, errors, history)


async def grade_exam(
    llm: LLMClient,
    info: SessionInfo,
    exam_type: ExamType,
    lines: Sequence[TimedLine],
    sections: Sequence[ExamSectionId],
    errors: Sequence[ErrorItem],
    *,
    current_level: str,
    history: Sequence[Mapping[SkillId, float]] = (),
    comprehension_hits: tuple[int, int] | None = None,
    help_requests: int = 0,
    model: str | None = None,
) -> ExamReport:
    """Bulletin d'examen (départ ou passage). `sections[i]` = section de la ligne `lines[i]`."""
    if len(sections) != len(lines):
        raise ValueError("`sections` doit donner la section de chaque ligne de la transcription.")
    metrics = compute_metrics(
        lines, errors, help_requests=help_requests, comprehension_hits=comprehension_hits
    )
    ctx = EvaluationContext(
        session_type="examen_placement" if exam_type == "placement" else "examen_level_up",
        target_level=info.target_level,
        current_level=current_level,
        transcript=lines,
        errors=errors,
        metrics=metrics,
        history=history,
        mission=info.mission_text,
        sections=sections,
    )
    output = await evaluate_session(llm, ctx, model=model)
    return build_exam_report(
        info, exam_type, current_level, output, metrics, lines, errors, history
    )
