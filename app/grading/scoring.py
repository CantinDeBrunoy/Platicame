"""Calculs de notes faits en code (jamais par le LLM).

Règles (prompts/03_evaluador.md, « Le système de notes ») :
- moyenne pondérée : grammaire 20 %, aisance 20 %, compréhension 20 %, vocabulaire 15 %,
  interaction 15 %, prononciation 10 % ;
- niveau global : moyenne pondérée des niveaux par compétence sur l'échelle 1–12
  (A1.1 = 1 … C2.2 = 12) ;
- déblocage d'un examen de passage : moyenne ≥ 14/20 sur les 5 derniers appels au niveau
  actuel, et compétences du parcours validées ;
- réussite d'un examen de passage : moyenne ≥ 12/20 et aucune compétence < 8/20.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import get_args

from app.shared.types import CefrLevel, ExamCondition, NextExam, SkillId, Trend

SKILLS: tuple[SkillId, ...] = get_args(SkillId)

WEIGHTS: dict[SkillId, float] = {
    "grammar": 0.20,
    "fluency": 0.20,
    "listening": 0.20,
    "vocabulary": 0.15,
    "interaction": 0.15,
    "pronunciation": 0.10,
}

CEFR_LEVELS: tuple[CefrLevel, ...] = get_args(CefrLevel)
# Échelle 1–12 : SUB_LEVELS[0] = « A1.1 » vaut 1, SUB_LEVELS[11] = « C2.2 » vaut 12.
SUB_LEVELS: tuple[str, ...] = tuple(f"{lvl}.{n}" for lvl in CEFR_LEVELS for n in (1, 2))

UNLOCK_WINDOW = 5  # nombre d'appels pris en compte pour débloquer un examen
UNLOCK_THRESHOLD = 14.0
PASS_AVERAGE = 12.0
PASS_MIN_SKILL = 8.0
TREND_THRESHOLD = 1.0  # écart (en points sur 20) à partir duquel une tendance n'est plus « flat »

# Les moyennes sont arrondies à 3 décimales : les notes sont en demi-points et les poids en
# multiples de 5 %, donc toute moyenne pondérée exacte tombe sur un multiple de 0,025. Arrondir
# évite qu'une erreur de virgule flottante (11,99999…) fasse rater un seuil de 12.
_DECIMALS = 3


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------


def round_half(grade: float) -> float:
    """Ramène une note dans [0, 20] et l'arrondit au demi-point le plus proche (x,25 → x,5)."""
    clamped = min(20.0, max(0.0, float(grade)))
    return math.floor(clamped * 2 + 0.5) / 2


def weighted_average(grades: Mapping[SkillId, float]) -> float:
    """Moyenne pondérée sur 20 des 6 compétences. Lève ValueError s'il en manque une."""
    missing = [s for s in SKILLS if s not in grades]
    if missing:
        raise ValueError(f"Compétences manquantes pour la moyenne : {', '.join(missing)}")
    return round(sum(WEIGHTS[s] * float(grades[s]) for s in SKILLS), _DECIMALS)


def mean(values: Sequence[float]) -> float | None:
    """Moyenne simple arrondie, ou None pour une liste vide."""
    if not values:
        return None
    return round(sum(values) / len(values), _DECIMALS)


# ---------------------------------------------------------------------------
# Niveaux
# ---------------------------------------------------------------------------


def level_to_index(sub_level: str) -> int:
    """« A1.1 » → 1 … « C2.2 » → 12. Lève ValueError pour un sous-niveau inconnu."""
    try:
        return SUB_LEVELS.index(sub_level) + 1
    except ValueError:
        raise ValueError(f"Sous-niveau CECR inconnu : {sub_level!r}") from None


def index_to_level(index: float) -> str:
    """Convertit un score de l'échelle 1–12 en sous-niveau, arrondi au plus proche.

    Arrondi « demi vers le haut » (6,5 → 7), puis borné à [1, 12].
    """
    rounded = math.floor(index + 0.5)
    return SUB_LEVELS[min(12, max(1, rounded)) - 1]


def cefr_of(sub_level: str) -> CefrLevel:
    """« B1.2 » → « B1 »."""
    level_to_index(sub_level)  # validation
    return sub_level.split(".")[0]  # type: ignore[return-value]


def global_level_score(levels: Mapping[SkillId, str]) -> float:
    """Niveau global sur l'échelle 1–12 : moyenne pondérée des niveaux par compétence."""
    missing = [s for s in SKILLS if s not in levels]
    if missing:
        raise ValueError(f"Niveaux manquants : {', '.join(missing)}")
    return round(sum(WEIGHTS[s] * level_to_index(levels[s]) for s in SKILLS), _DECIMALS)


def global_level(levels: Mapping[SkillId, str]) -> str:
    """Niveau global (sous-niveau) estimé à partir des niveaux par compétence."""
    return index_to_level(global_level_score(levels))


def next_cefr_level(sub_level: str) -> CefrLevel:
    """Niveau CECR visé par le prochain examen de passage (B1.1 ou B1.2 → B2 ; C2 reste C2)."""
    position = CEFR_LEVELS.index(cefr_of(sub_level))
    return CEFR_LEVELS[min(position + 1, len(CEFR_LEVELS) - 1)]


# ---------------------------------------------------------------------------
# Tendances
# ---------------------------------------------------------------------------


def trend(current: float, history: Sequence[float], threshold: float = TREND_THRESHOLD) -> Trend:
    """Tendance d'une note par rapport à la moyenne des notes passées.

    « up » si la note dépasse la moyenne d'au moins `threshold`, « down » si elle est en
    dessous d'au moins `threshold`, « flat » sinon ou s'il n'y a pas d'historique.
    """
    reference = mean(history)
    if reference is None:
        return "flat"
    delta = round(current - reference, _DECIMALS)
    if delta >= threshold:
        return "up"
    if delta <= -threshold:
        return "down"
    return "flat"


def skill_trends(
    current: Mapping[SkillId, float],
    history: Sequence[Mapping[SkillId, float]],
    threshold: float = TREND_THRESHOLD,
) -> dict[SkillId, Trend]:
    """Tendance de chaque compétence ; `history` = notes des appels précédents (dicts)."""
    return {
        skill: trend(current[skill], [h[skill] for h in history if skill in h], threshold)
        for skill in SKILLS
        if skill in current
    }


def history_means(history: Sequence[Mapping[SkillId, float]]) -> dict[SkillId, float]:
    """Moyenne historique de chaque compétence (seulement celles qui ont des données)."""
    result: dict[SkillId, float] = {}
    for skill in SKILLS:
        value = mean([h[skill] for h in history if skill in h])
        if value is not None:
            result[skill] = value
    return result


# ---------------------------------------------------------------------------
# Examens
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExamUnlock:
    """Résultat de la règle de déblocage de l'examen de passage."""

    unlocked: bool
    recent_average: float | None  # moyenne des derniers appels, None s'il n'y en a aucun
    sessions_considered: int
    conditions: list[ExamCondition] = field(default_factory=list)


def exam_unlock(
    recent_grades: Sequence[float],
    path_skills_validated: bool,
    *,
    window: int = UNLOCK_WINDOW,
    threshold: float = UNLOCK_THRESHOLD,
) -> ExamUnlock:
    """Règle de déblocage de l'examen de passage.

    `recent_grades` : notes globales (/20) des appels faits AU NIVEAU ACTUEL, dans l'ordre
    chronologique ; seules les `window` dernières comptent, et il en faut au moins `window`.
    `path_skills_validated` : les compétences du parcours de ce niveau sont-elles validées ?
    (calculé ailleurs, passé en paramètre).
    """
    last = list(recent_grades)[-window:] if window > 0 else []
    average = mean(last)
    enough = len(last) >= window
    grade_ok = enough and average is not None and average >= threshold
    shown = "—" if average is None else f"{average:.1f}".replace(".", ",")
    conditions = [
        ExamCondition(
            label=(
                f"Moyenne ≥ {threshold:g}/20 sur les {window} derniers appels "
                f"({shown}/20 sur {len(last)} appel{'s' if len(last) > 1 else ''})"
            ),
            met=grade_ok,
        ),
        ExamCondition(label="Compétences du parcours validées", met=path_skills_validated),
    ]
    return ExamUnlock(
        unlocked=grade_ok and path_skills_validated,
        recent_average=average,
        sessions_considered=len(last),
        conditions=conditions,
    )


def build_next_exam(
    current_level: str, recent_grades: Sequence[float], path_skills_validated: bool
) -> NextExam:
    """Construit le bloc `nextExam` du profil à partir de la règle de déblocage."""
    unlock = exam_unlock(recent_grades, path_skills_validated)
    return NextExam(
        target_level=next_cefr_level(current_level),
        unlocked=unlock.unlocked,
        conditions=unlock.conditions,
    )


def exam_passed(
    grades: Mapping[SkillId, float],
    *,
    min_average: float = PASS_AVERAGE,
    min_skill: float = PASS_MIN_SKILL,
) -> bool:
    """Réussite d'un examen de passage : moyenne ≥ 12/20 et aucune compétence < 8/20."""
    return weighted_average(grades) >= min_average and all(
        float(grades[s]) >= min_skill for s in SKILLS
    )
