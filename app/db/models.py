"""Types de l'API REST qui ne figurent pas dans `app/shared/types.py` (gelé).

Le contrat de prompts/01_gpt_interface.md ne donne que le nom de ces réponses (« bulletins de
période », « paramètres », « liste des jeux de rôle »…), sans leur forme exacte. Leur forme est
définie ici, sur la même base `ApiModel` (clés JSON en camelCase). À intégrer aux types partagés
par le manager si l'interface générée par GPT s'y branche telle quelle.
"""

from typing import Any, Literal

from pydantic import Field

from app.shared.types import (
    ApiModel,
    CefrLevel,
    ErrorCategory,
    ExamType,
    SkillScore,
)


def _optional(**kwargs: Any) -> Any:
    """Champ optionnel au sens TypeScript (`champ?: T`) : absent du JSON quand il vaut None.
    Équivalent local de la fonction privée des types partagés."""
    return Field(default=None, exclude_if=lambda value: value is None, **kwargs)


# ---------------------------------------------------------------------------
# Profil et onboarding
# ---------------------------------------------------------------------------

# Accents proposés à l'onboarding et dans les paramètres.
AccentId = Literal["neutral", "mexico", "colombia", "argentina", "chile", "peru", "mixed"]
# Objectifs proposés à l'onboarding.
GoalId = Literal["travel", "work", "studies", "culture", "dele"]
# Niveau de correction à l'oral (variable {{modo_correccion}} du tuteur).
CorrectionMode = Literal["none", "recast", "explicit"]


class OnboardingRequest(ApiModel):
    """Corps de PUT /api/profile/onboarding."""

    name: str = Field(min_length=1, max_length=60)
    accent: AccentId = "neutral"
    voice: str = ""
    goal: GoalId = "culture"
    daily_minutes: Literal[10, 20, 30] = 20


class OnboardingResponse(ApiModel):
    """Réponse de PUT /api/profile/onboarding : le profil enregistré."""

    name: str
    accent: AccentId
    voice: str
    goal: GoalId
    daily_minutes: int


# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------


class AppSettings(ApiModel):
    """Paramètres de l'application (GET /api/settings, réponse de PUT /api/settings)."""

    voice: str = "es-MX-female-1"
    accent: AccentId = "neutral"
    speech_rate: float = Field(default=1.0, ge=0.5, le=1.5)  # vitesse de parole du prof
    patience_sec: float = Field(default=1.2, ge=0.5, le=3.0)  # silence toléré avant de reprendre
    correction_mode: CorrectionMode = "recast"
    llm_model: str | None = None  # None = modèle par défaut de la configuration
    input_device_id: str | None = None
    output_device_id: str | None = None
    show_latency: bool = False


class AppSettingsUpdate(ApiModel):
    """Corps de PUT /api/settings : seuls les champs présents sont modifiés."""

    voice: str | None = None
    accent: AccentId | None = None
    speech_rate: float | None = Field(default=None, ge=0.5, le=1.5)
    patience_sec: float | None = Field(default=None, ge=0.5, le=3.0)
    correction_mode: CorrectionMode | None = None
    llm_model: str | None = None
    input_device_id: str | None = None
    output_device_id: str | None = None
    show_latency: bool | None = None


class Voice(ApiModel):
    """Voix du prof proposée dans les paramètres (GET /api/voices)."""

    id: str
    name: str
    accent: AccentId
    gender: Literal["female", "male"]
    engine: str
    sample_url: str | None = _optional()


class ModelInfo(ApiModel):
    """Modèle LLM disponible dans Ollama (GET /api/models)."""

    name: str
    size_bytes: int | None = _optional()
    parameter_size: str | None = _optional()
    family: str | None = _optional()


# ---------------------------------------------------------------------------
# Démarrage d'un appel ou d'un examen
# ---------------------------------------------------------------------------

CallMode = Literal["free", "roleplay", "debate", "review"]


class CallStartRequest(ApiModel):
    """Corps de POST /api/call/start."""

    mode: CallMode
    scenario_id: str | None = None
    skill_id: str | None = None  # id d'une compétence du parcours (GET /api/skills-tree)
    review_ids: list[str] | None = None


class ExamStartRequest(ApiModel):
    """Corps de POST /api/exam/start."""

    exam_type: ExamType


class SessionStarted(ApiModel):
    """Réponse de POST /api/call/start et /api/exam/start."""

    session_id: str


# ---------------------------------------------------------------------------
# Bulletins de période
# ---------------------------------------------------------------------------

Period = Literal["week", "month"]


class ReportCard(ApiModel):
    """Bulletin d'une période (GET /api/report-cards). Produit par T04 + évaluateur `periodo`."""

    id: str
    period: Period
    start_date: str  # date ISO 8601 (AAAA-MM-JJ), incluse
    end_date: str  # date ISO 8601 (AAAA-MM-JJ), incluse
    label: str  # ex. « Semaine du 7 décembre »
    sessions_count: int = Field(ge=0)
    total_minutes: int = Field(ge=0)
    average_grade20: float | None = Field(ge=0, le=20)
    skills: list[SkillScore]
    appreciation_fr: str
    objective_fr: str
    strengths_fr: list[str]
    weaknesses_fr: list[str]


# ---------------------------------------------------------------------------
# Parcours de compétences
# ---------------------------------------------------------------------------

SkillNodeState = Literal["locked", "in_progress", "validated"]


class SkillNode(ApiModel):
    """Une compétence du parcours (ex. « Raconter un souvenir »)."""

    id: str
    title: str
    description_fr: str
    structures: str  # structures clés en espagnol
    state: SkillNodeState
    mastery: float = Field(ge=0, le=1)


class SkillsTreeLevel(ApiModel):
    """Un niveau du parcours et ses compétences (GET /api/skills-tree)."""

    level: CefrLevel
    skills: list[SkillNode]


# ---------------------------------------------------------------------------
# Révisions
# ---------------------------------------------------------------------------

ReviewKind = Literal["error", "vocab"]


class ReviewItem(ApiModel):
    """Élément à réviser (GET /api/reviews/due)."""

    id: str
    kind: ReviewKind
    front: str  # ce que l'apprenant voit (phrase fautive, ou mot en espagnol)
    back: str  # la réponse (correction, ou traduction)
    hint_fr: str | None = _optional()  # explication ou exemple
    category: ErrorCategory | None = _optional()
    due_at: str  # ISO 8601
    session_id: str | None = _optional()


class ReviewAnswerRequest(ApiModel):
    """Corps de POST /api/reviews/:id/answer."""

    knew: bool


class ReviewAnswerResponse(ApiModel):
    """Réponse de POST /api/reviews/:id/answer : la prochaine échéance de la carte."""

    id: str
    knew: bool
    next_due_at: str


# ---------------------------------------------------------------------------
# Scénarios et personnages
# ---------------------------------------------------------------------------


class Character(ApiModel):
    """Personnage d'un jeu de rôle. Les champs en espagnol alimentent le prompt du tuteur."""

    name: str
    accent: str  # ex. « chilango (Ciudad de México) »
    personality_fr: str
    description_es: str  # {{descripcion_personaje}}
    caracter_es: str  # {{caracter}}
    voice: str  # id de voix (GET /api/voices)


class Scenario(ApiModel):
    """Jeu de rôle situé en Amérique latine (GET /api/scenarios)."""

    id: str
    title: str  # en français
    country: str
    city: str
    min_level: CefrLevel
    duration_min: int = Field(ge=1)
    description_fr: str
    character: Character
    situation_es: str  # {{situacion}}
    goal_es: str  # {{meta_alumno}}
    complications_es: str  # {{complicaciones}}


__all__ = [
    "AccentId",
    "AppSettings",
    "AppSettingsUpdate",
    "CallMode",
    "CallStartRequest",
    "Character",
    "CorrectionMode",
    "ExamStartRequest",
    "GoalId",
    "ModelInfo",
    "OnboardingRequest",
    "OnboardingResponse",
    "Period",
    "ReportCard",
    "ReviewAnswerRequest",
    "ReviewAnswerResponse",
    "ReviewItem",
    "ReviewKind",
    "Scenario",
    "SessionStarted",
    "SkillNode",
    "SkillNodeState",
    "SkillsTreeLevel",
    "Voice",
]
