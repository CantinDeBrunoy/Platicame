"""Plafonds de notes tirés des indicateurs calculés en code (décision du manager, T04b).

Pourquoi : sur le jeu de contrôle, l'évaluateur LLM surnote les élèves faibles en vocabulaire
et en interaction (12 au lieu de 8,5–9,5), alors qu'il cite lui-même les mots français et les
demandes d'aide. Un prof exigeant ne doit pas laisser un A2 faible débloquer un examen trop tôt.

Règles :
- un plafond ne fait que BAISSER une note (note finale = min(note du LLM, plafond)) ;
- aucun plafond quand la compétence est en « données insuffisantes » (la règle existante de
  `final_grades` s'applique alors) ;
- les plafonds qui dépendent du niveau (débit, longueur des répliques, erreurs) utilisent le
  niveau VISÉ de la session ; ils sont ignorés au placement, où aucun niveau n'est visé ;
- plusieurs plafonds sur une même compétence : le plus bas l'emporte, toutes les raisons sont
  gardées (pour le commentaire du bulletin).

Choix des seuils (mesurés sur les 8 transcriptions de evals/evaluador/, voir le rapport T04b) :
les deux élèves A2 faibles ont des répliques de 13–15 mots en moyenne, 6–7 erreurs pour
100 mots, ~52 mots/min, des demandes d'aide et de répétition ; tous les autres sont nettement
au-dessus des normes ci-dessous (marge d'au moins 15 %), donc aucun plafond ne les touche.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from app.grading.metrics import SessionMetrics
from app.shared.types import ErrorCategory, ErrorItem, SkillId

# ---------------------------------------------------------------------------
# Normes par niveau CECR (niveau visé de la session)
# ---------------------------------------------------------------------------

# Débit minimal attendu (mots par minute de parole de l'élève). En dessous : aisance ≤ 10.
WPM_MIN = {"A1": 40, "A2": 60, "B1": 80, "B2": 100, "C1": 115, "C2": 130}

# Longueur moyenne attendue d'une réplique (mots). En dessous, l'élève dépend du professeur.
TURN_LENGTH_NORM = {"A1": 10, "A2": 18, "B1": 22, "B2": 28, "C1": 32, "C2": 36}

# Erreurs pour 100 mots (variante_espana exclue) au-delà desquelles la grammaire n'est pas
# maîtrisée au niveau visé : grammaire ≤ 10 (« juste à la limite »).
ERRORS_PER_100_MAX = {"A1": 8.0, "A2": 5.0, "B1": 4.0, "B2": 3.0, "C1": 2.0, "C2": 1.5}

# Part de mots français au-delà de laquelle le recours au français est répété, pas accidentel.
# 3 % ≈ un mot français tous les 33 mots. Un « euh » isolé dans 100 mots ne fait que 1 %, et la
# liste de mots français est volontairement prudente : 1 % serait trop sensible au bruit.
FRENCH_PERCENT_MAX = 3.0


# ---------------------------------------------------------------------------
# Table des plafonds
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapContext:
    """Ce que les conditions des plafonds peuvent regarder."""

    metrics: SessionMetrics
    errors: tuple[ErrorItem, ...]
    level: str | None  # niveau CECR visé (« A2 »…), None au placement

    @property
    def french_errors(self) -> int:
        """Mots français relevés par le correcteur (catégorie uso_frances)."""
        return sum(1 for e in self.errors if e.category == ErrorCategory.USO_FRANCES)

    @property
    def lexical_gaps(self) -> int:
        """Trous lexicaux : demandes d'aide (mot, traduction) + mots dits en français."""
        return self.metrics.ayudas_pedidas + self.french_errors

    @property
    def needed_help(self) -> int:
        """Fois où l'élève a eu besoin du professeur : aides + demandes de répétition."""
        return self.metrics.ayudas_pedidas + self.metrics.repeticiones_pedidas


@dataclass(frozen=True)
class Cap:
    id: str
    skill: SkillId
    max_grade: float
    reason_fr: str  # texte pour le bulletin
    applies: Callable[[CapContext], bool]
    needs_level: bool = False


def _level_norm(table: dict[str, float], ctx: CapContext) -> float | None:
    return table.get(ctx.level) if ctx.level else None


def _low_wpm(ctx: CapContext) -> bool:
    norm = _level_norm(WPM_MIN, ctx)
    wpm = ctx.metrics.palabras_por_minuto
    return norm is not None and wpm is not None and wpm < norm


def _short_turns_with_help(ctx: CapContext) -> bool:
    norm = _level_norm(TURN_LENGTH_NORM, ctx)
    return norm is not None and ctx.metrics.longitud_media_enunciado < norm and ctx.needed_help >= 1


def _minimal_turns(ctx: CapContext) -> bool:
    norm = _level_norm(TURN_LENGTH_NORM, ctx)
    return norm is not None and ctx.metrics.longitud_media_enunciado < 0.6 * norm


def _too_many_errors(ctx: CapContext) -> bool:
    norm = _level_norm(ERRORS_PER_100_MAX, ctx)
    return norm is not None and ctx.metrics.errores_por_100_palabras.get("total", 0.0) > norm


CAPS: tuple[Cap, ...] = (
    # --- vocabulaire ------------------------------------------------------------------------
    Cap(
        "vocab_french", "vocabulary", 10.0,
        "Tu as souvent eu recours au français pendant l'appel.",
        lambda c: c.metrics.porcentaje_frances >= FRENCH_PERCENT_MAX,
    ),
    Cap(
        "vocab_gaps", "vocabulary", 10.0,
        "Il t'a manqué plusieurs mots : tu as demandé de l'aide ou dit des mots en français.",
        lambda c: c.lexical_gaps >= 2,
    ),
    Cap(
        "vocab_one_gap", "vocabulary", 13.0,
        "Il t'a manqué un mot pendant l'appel.",
        lambda c: c.lexical_gaps == 1,
    ),
    # --- compréhension orale ----------------------------------------------------------------
    Cap(
        "listening_repeat", "listening", 11.0,
        "Tu as eu besoin qu'on te répète une question.",
        lambda c: c.metrics.repeticiones_pedidas >= 1,
    ),
    # --- interaction ------------------------------------------------------------------------
    Cap(
        "interaction_repeat", "interaction", 11.0,
        "Tu as souvent eu besoin qu'on te répète.",
        lambda c: c.metrics.repeticiones_pedidas >= 2,
    ),
    Cap(
        "interaction_short_help", "interaction", 10.0,
        "Tes réponses étaient courtes pour ton niveau et tu as eu besoin de l'aide du prof.",
        _short_turns_with_help,
        needs_level=True,
    ),
    Cap(
        "interaction_minimal", "interaction", 10.0,
        "Tes réponses étaient très courtes : c'est le prof qui a porté la conversation.",
        _minimal_turns,
        needs_level=True,
    ),
    # --- grammaire --------------------------------------------------------------------------
    Cap(
        "grammar_errors", "grammar", 10.0,
        "Trop d'erreurs de grammaire pour ton niveau.",
        _too_many_errors,
        needs_level=True,
    ),
    # --- aisance ----------------------------------------------------------------------------
    Cap(
        "fluency_wpm", "fluency", 10.0,
        "Ton débit était lent pour ton niveau.",
        _low_wpm,
        needs_level=True,
    ),
)  # fmt: skip


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapApplied:
    """Un plafond déclenché sur une compétence."""

    cap_id: str
    max_grade: float
    reason_fr: str


@dataclass(frozen=True)
class GradeAdjustment:
    """Note du LLM, note retenue après plafonds, et plafonds déclenchés."""

    llm_grade: float
    final_grade: float
    caps: tuple[CapApplied, ...] = field(default_factory=tuple)

    @property
    def capped(self) -> bool:
        return self.final_grade < self.llm_grade


def triggered_caps(
    metrics: SessionMetrics, errors: tuple[ErrorItem, ...], level: str | None
) -> dict[SkillId, list[Cap]]:
    """Plafonds dont la condition est vraie, par compétence."""
    ctx = CapContext(metrics=metrics, errors=errors, level=level)
    out: dict[SkillId, list[Cap]] = {}
    for cap in CAPS:
        if cap.needs_level and level is None:
            continue
        if cap.applies(ctx):
            out.setdefault(cap.skill, []).append(cap)
    return out


def apply_caps(grade: float, caps: list[Cap], *, insufficient: bool) -> GradeAdjustment:
    """Applique les plafonds à une note (jamais vers le haut, jamais si données insuffisantes).

    Seuls les plafonds qui baissent effectivement la note sont gardés comme raisons.
    """
    if insufficient or not caps:
        return GradeAdjustment(grade, grade)
    effective = [c for c in caps if c.max_grade < grade]
    final = min([grade, *(c.max_grade for c in effective)])
    return GradeAdjustment(
        grade,
        final,
        tuple(CapApplied(c.id, c.max_grade, c.reason_fr) for c in effective),
    )
