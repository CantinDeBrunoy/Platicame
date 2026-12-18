"""Du résultat de l'orchestrateur au bulletin d'examen (ExamReport), via T04.

`grade_exam_result` appelle `app.grading.service.grade_exam` tel quel, avec :
- la transcription et l'épreuve de chaque ligne ;
- `comprehension_hits` = (bonnes réponses, questions qui ont reçu une réponse) de l'épreuve
  de compréhension ;
- `help_requests` = appuis sur le bouton d'aide ;
- `SessionInfo.target_level` : le sous-niveau visé (level_up) ou, au placement, le niveau
  estimé final de l'escalier (T04 l'exige comme sous-niveau valide et ne s'en sert pas pour
  noter un placement) ;
- `current_level` : le niveau actuel de l'élève (level_up) ou, au placement, le niveau estimé.

Examen ABANDONNÉ (l'élève a raccroché avant la clôture) : T04 note ce qui a été dit, puis ce
module applique la règle « un examen incomplet n'est jamais réussi » : en level_up,
`passed=False` et `resultLevel` = niveau actuel ; dans tous les cas, le commentaire commence par
`ABANDONED_EXAM_FR`.

Placement abandonné OU jugé incomplet par T04 (moins de 40 mots, compétence sans données) :
`resultLevel` ne peut pas dépasser le niveau estimé par l'escalier (un élève muet ne doit pas
être placé au niveau qu'imaginerait l'évaluateur).
"""

from collections.abc import Mapping, Sequence

from app.exam.session import ExamResult
from app.grading.reports import INCOMPLETE_EXAM_FR, SessionInfo
from app.grading.scoring import level_to_index
from app.grading.service import grade_exam
from app.llm.ollama import LLMClient
from app.shared.types import ErrorItem, ExamReport, SkillId

ABANDONED_EXAM_FR = (
    "Examen interrompu avant la fin : toutes les épreuves n'ont pas été passées, il ne peut "
    "donc pas être validé."
)


def session_info(result: ExamResult, *, session_id: str, date: str) -> SessionInfo:
    """Données de session attendues par T04."""
    target = result.target_level if result.exam_type == "level_up" else result.estimated_level
    return SessionInfo(
        session_id=session_id,
        date=date,
        mode="exam",
        duration_sec=result.duration_sec,
        target_level=target or result.estimated_level,
    )


async def grade_exam_result(
    llm: LLMClient,
    result: ExamResult,
    *,
    session_id: str,
    date: str,
    errors: Sequence[ErrorItem] = (),
    history: Sequence[Mapping[SkillId, float]] = (),
    model: str | None = None,
) -> ExamReport:
    """Bulletin d'examen. `errors` : ErrorItem du correcteur, `turnIndex` = indice de la ligne
    dans `result.lines`. `llm` / `model` : l'évaluateur (qwen3:14b par défaut, voir T04)."""
    current = result.current_level if result.exam_type == "level_up" else result.estimated_level
    report = await grade_exam(
        llm,
        session_info(result, session_id=session_id, date=date),
        result.exam_type,
        result.lines,
        result.sections,
        errors,
        current_level=current or result.estimated_level,
        history=history,
        comprehension_hits=result.comprehension_hits,
        help_requests=result.help_requests,
        model=model,
    )
    incomplete = report.teacher_comment_fr.startswith(INCOMPLETE_EXAM_FR)
    if result.completed and not incomplete:
        return report
    update: dict = {}
    if not result.completed:
        update["teacher_comment_fr"] = f"{ABANDONED_EXAM_FR} {report.teacher_comment_fr}"
        if result.exam_type == "level_up":
            update |= {"passed": False, "result_level": result.current_level}
    if result.exam_type == "placement" and level_to_index(report.result_level) > level_to_index(
        result.estimated_level
    ):
        update["result_level"] = result.estimated_level
    if not update:
        return report
    return ExamReport.model_validate(report.model_copy(update=update).model_dump())
