"""Plafonds de notes tirés des indicateurs calculés en code (décision du manager, T04b).

Pourquoi : sur le jeu de contrôle, l'évaluateur LLM surnote les élèves faibles en vocabulaire
et en interaction (12 au lieu de 8,5–9,5), alors qu'il cite lui-même les mots français et les
demandes d'aide. Un prof exigeant ne doit pas laisser un A2 faible débloquer un examen trop tôt.

Règles :
- un plafond ne fait que BAISSER une note (note finale = min(note du LLM, plafond)) ;
- aucun plafond quand la compétence est en « données insuffisantes » (la règle existante de
  `final_grades` s'applique alors) ;
- les plafonds qui dépendent du niveau (débit, longueur des répliques, erreurs) utilisent le
  niveau VISÉ de la session (sous-niveau « A2.1 » ou niveau « A2 ») ; ils sont ignorés au
  placement, où aucun niveau n'est visé ;
- une seule demande d'aide ou de répétition ne plafonne jamais un élève visant A2.2 ou plus :
  un bon élève a le droit de demander un mot ou de faire répéter une fois ;
- plusieurs plafonds sur une même compétence : le plus bas l'emporte, toutes les raisons sont
  gardées (pour le commentaire du bulletin).

Choix des seuils (mesurés sur les 8 transcriptions de evals/evaluador/, voir le rapport T04b) :
les deux élèves A2 faibles ont des répliques de 13–15 mots en moyenne, 6–7 erreurs pour
100 mots, ~52 mots/min, des demandes d'aide et de répétition. Les autres élèves sont au-dessus
des normes, mais parfois de peu : a2_plus fait 17,5 mots par réplique pour une norme de 18 et
b1 n'a que 9 % de marge en débit. C'est pourquoi une réplique un peu courte ne suffit pas :
il faut en plus au moins deux aides, ou des répliques sous 85 % de la norme. Ces seuils ont
été choisis en voyant les transcriptions A2 faibles, jeu de contrôle compris : ils restent à
valider sur des transcriptions réelles.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from app.grading.metrics import SessionMetrics
from app.shared.types import ErrorCategory, ErrorItem, SkillId

# ---------------------------------------------------------------------------
# Normes par niveau CECR (niveau visé de la session)
# ---------------------------------------------------------------------------
# A1 à B2 : ordres de grandeur recoupés avec les transcriptions de evals/evaluador/.
# C1 et C2 : HYPOTHÈSES extrapolées, sans aucune transcription derrière. À revoir dès qu'on
# aura des appels réels à ces niveaux.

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
        """Trous lexicaux : répliques où l'élève a demandé un mot ou l'a dit en français.

        Dédupliqué par réplique (turn_index) : « legumes… ¿cómo se dice légumes? » est à la fois
        une demande d'aide et une erreur uso_frances, mais un seul trou. Les appuis sur le
        bouton d'aide n'ont pas d'index de réplique : ils s'ajoutent un par un.
        """
        help_turns = set(self.metrics.turnos_ayuda)
        button = max(0, self.metrics.ayudas_pedidas - len(help_turns))
        french_turns = {
            e.turn_index for e in self.errors if e.category == ErrorCategory.USO_FRANCES
        }
        return button + len(help_turns | french_turns)



@dataclass(frozen=True)
class Cap:
    id: str
    skill: SkillId
    max_grade: float
    reason_fr: str  # texte pour le bulletin
    applies: Callable[[CapContext], bool]
    needs_level: bool = False


def _cefr(level: str | None) -> str | None:
    """« A2.1 » ou « A2 » → « A2 »."""
    return level[:2] if level else None


def _level_norm(table: dict[str, float], ctx: CapContext) -> float | None:
    cefr = _cefr(ctx.level)
    return table.get(cefr) if cefr else None


# Sous-niveaux visés où une seule demande de répétition suffit à plafonner la compréhension.
# Au-dessus (A2.2 et plus), et au placement, il en faut au moins deux.
ONE_REPEAT_LEVELS = frozenset({"A1", "A1.1", "A1.2", "A2", "A2.1"})

# Une réplique est « nettement courte » sous cette fraction de la norme de longueur.
SHORT_TURN_RATIO = 0.85


def _repeats_hurt_listening(ctx: CapContext) -> bool:
    needed = 1 if ctx.level in ONE_REPEAT_LEVELS else 2
    return ctx.metrics.repeticiones_pedidas >= needed


def _low_wpm(ctx: CapContext) -> bool:
    norm = _level_norm(WPM_MIN, ctx)
    wpm = ctx.metrics.palabras_por_minuto
    return norm is not None and wpm is not None and wpm < norm


def _short_turns_with_help(ctx: CapContext) -> bool:
    """Répliques sous la norme ET demandes d'aide (mot, traduction, bouton) : deux aides ou
    plus, ou une seule aide avec des répliques nettement courtes (< 85 % de la norme).

    Les répétitions ne comptent pas ici : elles ont leurs propres plafonds (listening_repeat,
    interaction_repeat). Une aide + une répétition ne font donc pas « deux aides ».
    """
    norm = _level_norm(TURN_LENGTH_NORM, ctx)
    if norm is None:
        return False
    length = ctx.metrics.longitud_media_enunciado
    helps = ctx.metrics.ayudas_pedidas
    if length >= norm or helps == 0:
        return False
    return helps >= 2 or length < SHORT_TURN_RATIO * norm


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
    # --- compréhension orale ----------------------------------------------------------------
    Cap(
        "listening_repeat", "listening", 11.0,
        "Tu as eu besoin qu'on te répète une question.",
        _repeats_hurt_listening,
    ),
    # --- interaction ------------------------------------------------------------------------
    Cap(
        "interaction_repeat", "interaction", 11.0,
        "Tu as souvent eu besoin qu'on te répète.",
        lambda c: c.metrics.repeticiones_pedidas >= 2,
    ),
    Cap(
        "interaction_short_help", "interaction", 10.0,
        "Tes réponses étaient courtes pour ton niveau et tu as souvent demandé de l'aide.",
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
