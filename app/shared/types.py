# GELÉ après T01 : toute modification passe par le manager.
"""Types partagés de Platícame.

- Les modèles « contrat d'API » sont les miroirs exacts des types TypeScript de
  prompts/01_gpt_interface.md (section « Contrat d'API »). Côté Python, les attributs sont
  en snake_case ; côté JSON, les clés sont en camelCase, comme dans le contrat.
- ErrorCategory reprend les 21 catégories de prompts/05_corrector.md.
- CorrectorOutput et EvaluatorOutput sont les sorties JSON des LLM correcteur et évaluateur,
  avec leurs clés telles quelles (camelCase pour le correcteur, espagnol pour l'évaluateur).
"""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter
from pydantic.alias_generators import to_camel

# ---------------------------------------------------------------------------
# Types simples
# ---------------------------------------------------------------------------

CefrLevel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]

# Sous-niveau CECR, ex. « B1.1 ». Équivaut à `${CefrLevel}.${1 | 2}` côté TypeScript.
SUB_LEVEL_PATTERN = r"^(A1|A2|B1|B2|C1|C2)\.(1|2)$"
SubLevel = Annotated[str, StringConstraints(pattern=SUB_LEVEL_PATTERN)]

SkillId = Literal["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"]

Trend = Literal["up", "down", "flat"]
Severity = Literal[1, 2, 3]
SessionMode = Literal["free", "roleplay", "debate", "review", "exam"]
ExamType = Literal["placement", "level_up"]
ExamSectionId = Literal["charla", "comprension", "gramatica", "rol", "opinion"]
Speaker = Literal["user", "teacher"]
TeacherState = Literal["listening", "thinking", "speaking", "waiting_patiently"]

# Note sur 20.
Grade20 = Annotated[float, Field(ge=0, le=20)]


class ErrorCategory(StrEnum):
    """Catégories d'erreurs partagées (prompts/05_corrector.md). Ne pas modifier d'un seul côté."""

    SER_ESTAR = "ser_estar"
    POR_PARA = "por_para"
    PRETERITO_IMPERFECTO = "preterito_imperfecto"
    PRETERITO_PERFECTO = "preterito_perfecto"
    SUBJUNTIVO = "subjuntivo"
    CONDICIONAL = "condicional"
    CONJUGACION = "conjugacion"
    CONCORDANCIA = "concordancia"
    ARTICULOS = "articulos"
    PREPOSICIONES = "preposiciones"
    PRONOMBRES = "pronombres"
    GUSTAR = "gustar"
    IMPERATIVO = "imperativo"
    ORDEN_PALABRAS = "orden_palabras"
    FALSOS_AMIGOS = "falsos_amigos"
    GALICISMO = "galicismo"
    LEXICO_IMPRECISO = "lexico_impreciso"
    REGISTRO = "registro"
    USO_FRANCES = "uso_frances"
    VARIANTE_ESPANA = "variante_espana"  # pas une erreur : simple note, gravité 1
    OTRO = "otro"


# ---------------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------------


class ApiModel(BaseModel):
    """Base des types du contrat d'API : clés JSON en camelCase, champs inconnus refusés."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
        extra="forbid",
    )


def _is_none(value: object) -> bool:
    return value is None


def _optional(**kwargs):
    """Champ optionnel au sens TypeScript (`champ?: T`) : absent du JSON quand il vaut None."""
    return Field(default=None, exclude_if=_is_none, **kwargs)


# ---------------------------------------------------------------------------
# Contrat d'API (miroir de src/api/types.ts)
# ---------------------------------------------------------------------------


class SkillScore(ApiModel):
    skill: SkillId
    grade20: Grade20
    level: CefrLevel
    trend: Trend


class Mission(ApiModel):
    """Mission du jour : `{ text: string; done: boolean }`."""

    text: str
    done: bool


class ExamCondition(ApiModel):
    label: str
    met: bool


class NextExam(ApiModel):
    target_level: CefrLevel
    unlocked: bool
    conditions: list[ExamCondition]


class Profile(ApiModel):
    name: str
    global_level: SubLevel
    progress_to_next: float = Field(ge=0, le=1)
    skills: list[SkillScore]
    streak_days: int = Field(ge=0)
    xp: int = Field(ge=0)
    placement_done: bool
    due_reviews: int = Field(ge=0)
    daily_mission: Mission | None  # clé obligatoire, valeur null possible
    next_exam: NextExam


class ErrorItem(ApiModel):
    id: str
    original: str
    correction: str
    explanation_fr: str
    # `string` dans le contrat TypeScript ; côté backend, toujours une des catégories partagées.
    category: ErrorCategory
    severity: Severity
    turn_index: int = Field(ge=0)


class VocabItem(ApiModel):
    word: str
    translation_fr: str
    example: str
    audio_url: str | None = _optional()


class TranscriptLine(ApiModel):
    speaker: Speaker
    text: str
    error_ids: list[str]


class SessionReport(ApiModel):
    session_id: str
    date: str  # date ISO 8601
    mode: SessionMode
    duration_sec: int = Field(ge=0)
    target_level: SubLevel
    grade20: Grade20
    skills: list[SkillScore]
    teacher_comment_fr: str
    top_errors: list[ErrorItem]
    all_errors: list[ErrorItem]
    new_vocab: list[VocabItem]
    transcript: list[TranscriptLine]
    xp_gained: int = Field(ge=0)
    mission: Mission | None = _optional()


class ExamSectionResult(ApiModel):
    id: ExamSectionId
    grade20: Grade20
    comment_fr: str


class ExamReport(SessionReport):
    exam_type: ExamType
    result_level: SubLevel
    passed: bool | None = _optional()
    sections: list[ExamSectionResult]
    strengths_fr: list[str]
    weaknesses_fr: list[str]
    study_plan_fr: list[str]


# ---------------------------------------------------------------------------
# Événements temps réel pendant un appel (serveur → interface), discriminés par `type`
# ---------------------------------------------------------------------------


class StateEvent(ApiModel):
    type: Literal["state"] = "state"
    value: TeacherState


class TranscriptEvent(ApiModel):
    type: Literal["transcript"] = "transcript"
    speaker: Speaker
    text: str
    final: bool
    turn_index: int = Field(ge=0)


class CorrectionEvent(ApiModel):
    type: Literal["correction"] = "correction"
    error: ErrorItem


class ExamSectionEvent(ApiModel):
    type: Literal["exam_section"] = "exam_section"
    section: ExamSectionId
    remaining_sec: int = Field(ge=0)


class LatencyEvent(ApiModel):
    type: Literal["latency"] = "latency"
    ms: float = Field(ge=0)


class CallEndedEvent(ApiModel):
    type: Literal["call_ended"] = "call_ended"
    session_id: str
    report_ready: bool


LiveEvent = Annotated[
    StateEvent
    | TranscriptEvent
    | CorrectionEvent
    | ExamSectionEvent
    | LatencyEvent
    | CallEndedEvent,
    Field(discriminator="type"),
]
LiveEventAdapter: TypeAdapter[LiveEvent] = TypeAdapter(LiveEvent)


# ---------------------------------------------------------------------------
# Événements envoyés par l'interface (interface → serveur)
# ---------------------------------------------------------------------------


class HelpRequestEvent(ApiModel):
    type: Literal["help_request"] = "help_request"


class ToggleSubtitlesEvent(ApiModel):
    type: Literal["toggle_subtitles"] = "toggle_subtitles"
    value: bool


class HangUpEvent(ApiModel):
    type: Literal["hang_up"] = "hang_up"


ClientEvent = Annotated[
    HelpRequestEvent | ToggleSubtitlesEvent | HangUpEvent,
    Field(discriminator="type"),
]
ClientEventAdapter: TypeAdapter[ClientEvent] = TypeAdapter(ClientEvent)


# ---------------------------------------------------------------------------
# Sortie du correcteur (prompts/05_corrector.md, « Schéma JSON de sortie »)
# ---------------------------------------------------------------------------


class LlmOutputModel(BaseModel):
    """Base des sorties JSON des LLM : clés conservées telles quelles, champs en trop ignorés."""

    model_config = ConfigDict(extra="ignore")


class CorrectorError(LlmOutputModel):
    """Une erreur renvoyée par le correcteur. Le code ajoute ensuite `id` et `turnIndex`."""

    original: str
    correction: str
    explanationFr: str  # clé JSON du schéma, gardée telle quelle
    category: ErrorCategory
    severity: Severity
    beyondLevel: bool


class CorrectorOutput(LlmOutputModel):
    errors: list[CorrectorError] = Field(max_length=5)
    goodPoints: list[str] = Field(max_length=2)


# ---------------------------------------------------------------------------
# Sortie de l'évaluateur (prompts/03_evaluador.md, « Schéma JSON de sortie »)
# ---------------------------------------------------------------------------


class Competencia(LlmOutputModel):
    skill: SkillId
    nota20: Grade20
    nivel: SubLevel
    justificacion: str
    datos_insuficientes: bool


class VocabularioNuevo(LlmOutputModel):
    palabra: str
    traduccion_fr: str
    ejemplo: str


class Seccion(LlmOutputModel):
    id: ExamSectionId
    nota20: Grade20
    comentario_fr: str


class EvaluatorOutput(LlmOutputModel):
    """Sortie de l'évaluateur. Les champs optionnels ne sont remplis qu'en examen."""

    competencias: list[Competencia] = Field(min_length=6, max_length=6)
    comentario_fr: str
    top_errores: list[str] = Field(max_length=3)  # ids d'ErrorItem
    vocabulario_nuevo: list[VocabularioNuevo]
    mision_cumplida: bool | None  # clé obligatoire, null s'il n'y avait pas de mission
    secciones: list[Seccion] | None = None
    techo_gramatical: str | None = None
    puntos_fuertes_fr: list[str] | None = None
    puntos_debiles_fr: list[str] | None = None
    plan_estudio_fr: list[str] | None = None


class EvaluatorPeriodOutput(LlmOutputModel):
    """Sortie de l'évaluateur en mode `periodo` (bulletin de la semaine ou du mois)."""

    apreciacion_fr: str
    objetivo_fr: str
