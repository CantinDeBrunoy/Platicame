"""Assemblage des bilans : SessionReport (appel), ExamReport (examen), PeriodReport (bulletin).

Le LLM fournit les notes par compétence et les textes ; ce module :
- normalise les notes (demi-points, bornes 0–20) ;
- applique la règle « données insuffisantes » (moins de 40 mots : note = moyenne historique) ;
- calcule la moyenne pondérée, le niveau global, les tendances, la réussite d'un examen ;
- convertit le tout dans les types gelés du contrat d'API.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.grading.caps import GradeAdjustment, apply_caps, triggered_caps
from app.grading.metrics import SessionMetrics, TimedLine
from app.grading.scoring import (
    SKILLS,
    cefr_of,
    exam_passed,
    global_level,
    history_means,
    level_to_index,
    mean,
    round_half,
    skill_trends,
    weighted_average,
)
from app.shared.types import (
    ErrorItem,
    EvaluatorOutput,
    EvaluatorPeriodOutput,
    ExamReport,
    ExamSectionResult,
    ExamType,
    Mission,
    SessionMode,
    SessionReport,
    SkillId,
    SkillScore,
    TranscriptLine,
    VocabItem,
)

TOP_ERRORS = 3

# ---------------------------------------------------------------------------
# Notes finales d'une session
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SessionGrades:
    """Notes définitives d'une session, après les règles appliquées en code."""

    grades: dict[SkillId, float]
    levels: dict[SkillId, str]
    insufficient: dict[SkillId, bool]
    average: float  # moyenne pondérée sur 20
    # Note du LLM, note retenue et plafonds déclenchés, par compétence (voir caps.py).
    adjustments: dict[SkillId, GradeAdjustment] = field(default_factory=dict)

    @property
    def llm_grades(self) -> dict[SkillId, float]:
        """Notes du LLM (au demi-point), avant les plafonds."""
        return {s: a.llm_grade for s, a in self.adjustments.items()} or dict(self.grades)

    def cap_reasons_fr(self) -> list[str]:
        """Raisons des plafonds appliqués, sans doublon, pour le commentaire du bulletin."""
        reasons = [c.reason_fr for a in self.adjustments.values() for c in a.caps]
        return list(dict.fromkeys(reasons))

    def capped_skills(self) -> list[SkillId]:
        """Compétences dont la note a été baissée par un plafond (ordre canonique)."""
        return [s for s in SKILLS if s in self.adjustments and self.adjustments[s].capped]


# ---------------------------------------------------------------------------
# Commentaire du bulletin et plafonds
# ---------------------------------------------------------------------------

# Mots par lesquels le commentaire (en français) désigne chaque compétence.
_SKILL_WORDS_FR: dict[SkillId, tuple[str, ...]] = {
    "listening": ("compréhension", "comprends", "comprendre", "écoute"),
    "fluency": ("aisance", "fluidité", "débit", "fluide"),
    "grammar": ("grammaire", "conjugaison", "conjugues", "temps verbaux", "accords"),
    "vocabulary": ("vocabulaire", "mots", "lexique"),
    "pronunciation": ("prononciation", "accent"),
    "interaction": ("interaction", "échange", "conversation", "réponses", "relances"),
}
# Marques d'éloge : une phrase qui en contient une et cite une compétence plafonnée est retirée.
_PRAISE_FR = (
    "bravo", "excellent", "très bien", "bien joué", "félicit", "solide", "riche", "varié",
    "impeccable", "parfait", "très bon", "très bonne", "belle", "beau", "aisé", "à l'aise",
    "point fort", "maîtris",
)  # fmt: skip
CAPS_INTRO_FR = "Notes plafonnées :"
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]*\s*")


def _praises_capped_skill(sentence: str, skills: Sequence[SkillId]) -> bool:
    low = sentence.lower()
    if not any(p in low for p in _PRAISE_FR):
        return False
    return any(w in low for s in skills for w in _SKILL_WORDS_FR[s])


def comment_with_caps(comment: str, grades: SessionGrades) -> str:
    """Commentaire du bulletin cohérent avec les plafonds.

    Heuristique (le texte vient du LLM) : on retire les phrases qui félicitent une compétence
    plafonnée (marque d'éloge + mot désignant la compétence), puis on ajoute les raisons des
    plafonds. Sans plafond effectif, le commentaire est rendu tel quel.
    """
    capped = grades.capped_skills()
    if not capped:
        return comment.strip()
    kept = [
        s for s in _SENTENCE_RE.findall(comment.strip()) if not _praises_capped_skill(s, capped)
    ]
    reasons = " ".join(grades.cap_reasons_fr())
    return " ".join(["".join(kept).strip(), CAPS_INTRO_FR, reasons]).strip()


def strengths_with_caps(strengths: Sequence[str], grades: SessionGrades) -> list[str]:
    """Points forts d'un examen, sans ceux qui félicitent une compétence plafonnée."""
    capped = grades.capped_skills()
    return [s for s in strengths if not _praises_capped_skill(s, capped)] if capped else list(
        strengths
    )


def final_grades(
    output: EvaluatorOutput,
    metrics: SessionMetrics,
    history: Sequence[Mapping[SkillId, float]] = (),
    *,
    use_history: bool = True,
    errors: Sequence[ErrorItem] = (),
    level: str | None = None,
) -> SessionGrades:
    """Notes par compétence retenues pour la session.

    - chaque note est ramenée au demi-point et dans [0, 20] (`round_half` : 7,75 → 8,0).
      C'est cette note arrondie qui sert ensuite à la moyenne et à la règle de réussite
      d'un examen (`exam_passed`) ;
    - si la session a trop peu de mots (metrics.datos_insuficientes), toutes les compétences
      sont marquées « données insuffisantes » ;
    - en appel normal (`use_history=True`), une compétence marquée « données insuffisantes »
      prend sa moyenne historique quand il y en a une (règle 1 du prompt, appliquée en code
      pour qu'elle soit stable) ; sans historique, la note prudente du LLM est gardée ;
    - en examen (`use_history=False`), l'historique n'est JAMAIS repris : un examen se juge
      sur ce que l'élève y a montré (voir `build_exam_report`) ;
    - enfin, les PLAFONDS tirés des indicateurs (caps.py) s'appliquent avant la moyenne :
      ils ne font que baisser une note, et jamais sur une compétence en « données
      insuffisantes ». `level` = sous-niveau visé (« A2.1 ») ; None (placement) = seuls les
      plafonds indépendants du niveau s'appliquent. `errors` sert à compter les mots dits en
      français (catégorie uso_frances).
    """
    by_skill = {c.skill: c for c in output.competencias}
    previous = history_means(history) if use_history else {}
    caps = triggered_caps(metrics, tuple(errors), level)
    adjustments: dict[SkillId, GradeAdjustment] = {}
    grades: dict[SkillId, float] = {}
    levels: dict[SkillId, str] = {}
    insufficient: dict[SkillId, bool] = {}
    for skill in SKILLS:
        comp = by_skill[skill]
        flagged = comp.datos_insuficientes or metrics.datos_insuficientes
        grade = round_half(comp.nota20)
        if flagged and skill in previous:
            grade = round_half(previous[skill])
        adjustment = apply_caps(grade, caps.get(skill, []), insufficient=flagged)
        adjustments[skill] = adjustment
        grade = adjustment.final_grade
        grades[skill] = grade
        levels[skill] = comp.nivel
        insufficient[skill] = flagged
    return SessionGrades(grades, levels, insufficient, weighted_average(grades), adjustments)


def skill_scores(
    grades: SessionGrades, history: Sequence[Mapping[SkillId, float]] = ()
) -> list[SkillScore]:
    """SkillScore de chaque compétence, dans l'ordre canonique, avec la tendance."""
    trends = skill_trends(grades.grades, history)
    return [
        SkillScore(
            skill=skill,
            grade20=grades.grades[skill],
            level=cefr_of(grades.levels[skill]),
            trend=trends[skill],
        )
        for skill in SKILLS
    ]


# ---------------------------------------------------------------------------
# Erreurs, vocabulaire, transcription
# ---------------------------------------------------------------------------


def pick_top_errors(
    chosen_ids: Sequence[str], errors: Sequence[ErrorItem], limit: int = TOP_ERRORS
) -> list[ErrorItem]:
    """Erreurs à travailler : celles choisies par le LLM (ids inconnus ignorés), complétées si
    besoin par les plus graves puis les plus fréquentes par catégorie. `variante_espana` n'est
    jamais retenue (ce n'est pas une erreur)."""
    usable = [e for e in errors if e.category.value != "variante_espana"]
    by_id = {e.id: e for e in usable}
    picked: list[ErrorItem] = []
    for error_id in chosen_ids:
        if error_id in by_id and by_id[error_id] not in picked:
            picked.append(by_id[error_id])
    if len(picked) < limit:
        frequency = Counter(e.category for e in usable)
        rest = sorted(
            (e for e in usable if e not in picked),
            key=lambda e: (-e.severity, -frequency[e.category], e.turn_index),
        )
        seen_categories = {e.category for e in picked}
        # D'abord une erreur par catégorie, puis le reste.
        for e in [e for e in rest if e.category not in seen_categories] + rest:
            if len(picked) >= limit:
                break
            if e not in picked:
                picked.append(e)
                seen_categories.add(e.category)
    return picked[:limit]


def build_transcript(
    lines: Sequence[TimedLine], errors: Sequence[ErrorItem]
) -> list[TranscriptLine]:
    """Transcription du bilan ; `errorIds` relie chaque ligne aux erreurs dont le `turnIndex`
    est l'indice de cette ligne."""
    ids_by_turn: dict[int, list[str]] = {}
    for e in errors:
        ids_by_turn.setdefault(e.turn_index, []).append(e.id)
    return [
        TranscriptLine(speaker=line.speaker, text=line.text, error_ids=ids_by_turn.get(i, []))
        for i, line in enumerate(lines)
    ]


def build_vocab(output: EvaluatorOutput) -> list[VocabItem]:
    seen: set[str] = set()
    items: list[VocabItem] = []
    for v in output.vocabulario_nuevo:
        key = v.palabra.strip().lower()
        if key and key not in seen:
            seen.add(key)
            items.append(
                VocabItem(word=v.palabra.strip(), translation_fr=v.traduccion_fr, example=v.ejemplo)
            )
    return items[:8]


def xp_for_session(duration_sec: int, average: float) -> int:
    """XP gagnés : 10 par minute d'appel, plus 5 par point au-dessus de 10/20.

    Règle provisoire (non fixée par docs/PLAN.md), isolée ici pour être facile à changer.
    """
    return max(0, duration_sec // 60 * 10 + int(max(0.0, average - 10) * 5))


# ---------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------


@dataclass
class SessionInfo:
    """Données de la session qui ne viennent pas de l'évaluateur."""

    session_id: str
    date: str  # ISO 8601
    mode: SessionMode
    duration_sec: int
    target_level: str  # sous-niveau visé, ex. « B1.1 »
    mission_text: str | None = None
    xp_gained: int | None = None  # None = calculé par xp_for_session


def _session_fields(
    info: SessionInfo,
    output: EvaluatorOutput,
    metrics: SessionMetrics,
    lines: Sequence[TimedLine],
    errors: Sequence[ErrorItem],
    history: Sequence[Mapping[SkillId, float]],
    *,
    use_history: bool = True,
    cap_level: str | None = None,
) -> tuple[SessionGrades, dict]:
    grades = final_grades(
        output, metrics, history, use_history=use_history, errors=errors, level=cap_level
    )
    mission = None
    if info.mission_text:
        mission = Mission(text=info.mission_text, done=bool(output.mision_cumplida))
    fields = {
        "session_id": info.session_id,
        "date": info.date,
        "mode": info.mode,
        "duration_sec": info.duration_sec,
        "target_level": info.target_level,
        "grade20": round(grades.average, 2),
        "skills": skill_scores(grades, history),
        "teacher_comment_fr": comment_with_caps(output.comentario_fr, grades),
        "top_errors": pick_top_errors(output.top_errores, errors),
        "all_errors": list(errors),
        "new_vocab": build_vocab(output),
        "transcript": build_transcript(lines, errors),
        "xp_gained": (
            info.xp_gained
            if info.xp_gained is not None
            else xp_for_session(info.duration_sec, grades.average)
        ),
        "mission": mission,
    }
    return grades, fields


def build_session_report(
    info: SessionInfo,
    output: EvaluatorOutput,
    metrics: SessionMetrics,
    lines: Sequence[TimedLine],
    errors: Sequence[ErrorItem],
    history: Sequence[Mapping[SkillId, float]] = (),
) -> SessionReport:
    """Bilan d'un appel (contrat d'API : SessionReport)."""
    _, fields = _session_fields(
        info, output, metrics, lines, errors, history, cap_level=info.target_level
    )
    return SessionReport(**fields)


INCOMPLETE_EXAM_FR = (
    "Examen incomplet : tu n'as pas assez parlé pour qu'on puisse évaluer toutes les "
    "compétences, il ne peut donc pas être validé."
)


def exam_incomplete(grades: SessionGrades) -> bool:
    """Un examen est incomplet si une compétence (ou la session entière, < 40 mots) manque de
    données."""
    return any(grades.insufficient.values())


def build_exam_report(
    info: SessionInfo,
    exam_type: ExamType,
    current_level: str,
    output: EvaluatorOutput,
    metrics: SessionMetrics,
    lines: Sequence[TimedLine],
    errors: Sequence[ErrorItem],
    history: Sequence[Mapping[SkillId, float]] = (),
) -> ExamReport:
    """Bulletin d'examen (contrat d'API : ExamReport).

    Les notes viennent uniquement de l'examen : l'historique ne remplace jamais une note
    (`use_history=False`) ; il ne sert qu'aux tendances. La règle de réussite s'applique aux
    notes arrondies au demi-point (7,75 → 8,0 : la compétence n'est pas « sous 8 »).

    - placement : `resultLevel` = niveau global estimé à partir des niveaux par compétence,
      `passed` absent ;
    - level_up : `passed` = règle de réussite (moyenne ≥ 12, aucune compétence < 8) ;
      `resultLevel` = niveau visé (`info.target_level`) si réussi, sinon `current_level`.

    Examen INCOMPLET (moins de 40 mots de l'élève, ou une compétence marquée
    `datos_insuficientes`) : il n'est jamais réussi. En level_up, `passed` = False et
    `resultLevel` = `current_level` ; au placement, `resultLevel` = le plus bas des niveaux par
    compétence (estimation prudente). Le commentaire commence par « Examen incomplet ».
    """
    grades, fields = _session_fields(
        info,
        output,
        metrics,
        lines,
        errors,
        history,
        use_history=False,
        # Placement : aucun niveau visé, seuls les plafonds indépendants du niveau.
        cap_level=None if exam_type == "placement" else info.target_level,
    )
    incomplete = exam_incomplete(grades)
    if exam_type == "placement":
        passed = None
        result_level = (
            min(grades.levels.values(), key=level_to_index)
            if incomplete
            else global_level(grades.levels)
        )
    else:
        passed = not incomplete and exam_passed(grades.grades)
        result_level = info.target_level if passed else current_level
    if incomplete:
        fields["teacher_comment_fr"] = (
            INCOMPLETE_EXAM_FR + " " + fields["teacher_comment_fr"]
        ).strip()
    sections = [
        ExamSectionResult(id=s.id, grade20=round_half(s.nota20), comment_fr=s.comentario_fr)
        for s in output.secciones or []
    ]
    return ExamReport(
        **fields,
        exam_type=exam_type,
        result_level=result_level,
        passed=passed,
        sections=sections,
        strengths_fr=strengths_with_caps(output.puntos_fuertes_fr or [], grades),
        weaknesses_fr=list(output.puntos_debiles_fr or []),
        study_plan_fr=list(output.plan_estudio_fr or []),
    )


# ---------------------------------------------------------------------------
# Bulletin de période (type propre à ce module : absent du contrat d'API gelé)
# ---------------------------------------------------------------------------


class PeriodReport(BaseModel):
    """Bulletin de la semaine ou du mois."""

    period: str
    sessions: int
    averages: dict[str, float]  # par compétence + « global »
    previous_averages: dict[str, float] | None
    trends: dict[str, str]
    appreciation_fr: str
    objective_fr: str


def period_averages(sessions: Sequence[Mapping[SkillId, float]]) -> dict[str, float]:
    """Moyenne de chaque compétence sur la période, et « global » = moyenne des moyennes
    pondérées de chaque session."""
    result: dict[str, float] = {}
    for skill in SKILLS:
        value = mean([s[skill] for s in sessions if skill in s])
        if value is not None:
            result[skill] = round(value, 2)
    complete = [s for s in sessions if all(k in s for k in SKILLS)]
    overall = mean([weighted_average(s) for s in complete])
    if overall is not None:
        result["global"] = round(overall, 2)
    return result


def build_period_report(
    period: str,
    sessions: Sequence[Mapping[SkillId, float]],
    previous_sessions: Sequence[Mapping[SkillId, float]],
    output: EvaluatorPeriodOutput,
) -> PeriodReport:
    averages = period_averages(sessions)
    previous = period_averages(previous_sessions) if previous_sessions else None
    trends: dict[str, str] = {}
    for key, value in averages.items():
        if previous and key in previous:
            delta = value - previous[key]
            trends[key] = "up" if delta >= 1 else "down" if delta <= -1 else "flat"
        else:
            trends[key] = "flat"
    return PeriodReport(
        period=period,
        sessions=len(sessions),
        averages=averages,
        previous_averages=previous,
        trends=trends,
        appreciation_fr=output.apreciacion_fr.strip(),
        objective_fr=output.objetivo_fr.strip(),
    )
