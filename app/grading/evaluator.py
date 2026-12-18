"""Appel du LLM évaluateur (prompts/03_evaluador.md) : notes par compétence et appréciations.

Le LLM ne fait AUCUN calcul : il donne une note par compétence, des niveaux, des textes.
Les moyennes, le niveau global et la réussite des examens sont calculés dans scoring.py.

- `evaluate_session` : appel normal ou examen → EvaluatorOutput ;
- `evaluate_period` : mode `periodo` (bulletin de la semaine ou du mois) → EvaluatorPeriodOutput.

Chaque appel passe par `chat_json` avec le schéma du prompt (paramètre `format` d'Ollama).
Une sortie invalide (JSON non conforme, compétences en double, sections d'examen manquantes)
donne lieu à UNE nouvelle tentative ; au deuxième échec, EvaluatorError.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal, get_args

from app.config import Settings, get_settings
from app.grading.metrics import SessionMetrics, TimedLine
from app.grading.scoring import SKILLS
from app.llm.ollama import ChatMessage, LLMClient, LLMError
from app.prompts import load_block, render
from app.shared.types import (
    ErrorItem,
    EvaluatorOutput,
    EvaluatorPeriodOutput,
    ExamSectionId,
    SkillId,
)

PROMPT_FILE = "03_evaluador.md"
HEADING_SYSTEM = "Prompt système (appel normal et examen)"
HEADING_EXAM = "Bloc ajouté pour les examens (`examen_placement` / `examen_level_up`)"
HEADING_SCHEMA = "Schéma JSON de sortie"
HEADING_PERIOD = "Mode `periodo` (bulletin de la semaine ou du mois)"

SessionType = Literal["conversacion", "examen_placement", "examen_level_up"]
EXAM_SECTIONS: tuple[ExamSectionId, ...] = get_args(ExamSectionId)

# Températures recommandées par le prompt : 0,1 pour la notation, 0,4 pour l'appréciation.
GRADING_TEMPERATURE = 0.1
PERIOD_TEMPERATURE = 0.4
MAX_ATTEMPTS = 2  # un essai + une nouvelle tentative

SPEAKER_LABELS = {"user": "Alumno", "teacher": "Profe"}


class EvaluatorError(RuntimeError):
    """L'évaluateur n'a pas produit de sortie valide après la nouvelle tentative."""


# ---------------------------------------------------------------------------
# Contexte d'une évaluation
# ---------------------------------------------------------------------------


@dataclass
class EvaluationContext:
    """Tout ce que l'évaluateur reçoit pour une session.

    `history` : notes par compétence des dernières sessions (au plus 5), la plus ancienne
    d'abord. `sections` : pour un examen, section de chaque réplique (même longueur que
    `transcript`) ; sinon None.
    """

    session_type: SessionType
    target_level: str
    current_level: str
    transcript: Sequence[TimedLine]
    errors: Sequence[ErrorItem]
    metrics: SessionMetrics
    history: Sequence[Mapping[SkillId, float]] = field(default_factory=list)
    mission: str | None = None
    sections: Sequence[ExamSectionId] | None = None

    @property
    def is_exam(self) -> bool:
        return self.session_type != "conversacion"


# ---------------------------------------------------------------------------
# Construction du prompt
# ---------------------------------------------------------------------------


@lru_cache
def evaluator_schema() -> dict[str, Any]:
    """Schéma JSON de sortie, lu dans le prompt (source de vérité)."""
    return json.loads(load_block(PROMPT_FILE, HEADING_SCHEMA))


def format_transcript(
    lines: Sequence[TimedLine], sections: Sequence[ExamSectionId] | None = None
) -> str:
    """Transcription numérotée : « [3] Alumno: … ». Le numéro est l'indice de la ligne, celui
    qu'utilise `turnIndex` des erreurs. En examen, un titre marque le début de chaque section."""
    out: list[str] = []
    current: str | None = None
    for i, line in enumerate(lines):
        if sections is not None and sections[i] != current:
            current = sections[i]
            out.append(f"=== SECCIÓN: {current} ===")
        out.append(f"[{i}] {SPEAKER_LABELS[line.speaker]}: {line.text.strip()}")
    return "\n".join(out)


def format_errors(errors: Sequence[ErrorItem]) -> str:
    if not errors:
        return "(ninguno)"
    rows = [
        {
            "id": e.id,
            "turno": e.turn_index,
            "original": e.original,
            "correccion": e.correction,
            "categoria": e.category.value,
            "gravedad": e.severity,
        }
        for e in errors
    ]
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


def format_history(history: Sequence[Mapping[SkillId, float]]) -> str:
    """Moyenne par compétence des dernières sessions (au plus 5), calculée en code."""
    last = list(history)[-5:]
    if not last:
        return "sin historial (primera sesión)"
    means = {}
    for skill in SKILLS:
        values = [h[skill] for h in last if skill in h]
        if values:
            means[skill] = round(sum(values) / len(values), 1)
    return f"{json.dumps(means, ensure_ascii=False)} (sobre {len(last)} sesiones)"


def build_messages(ctx: EvaluationContext) -> list[ChatMessage]:
    """Messages envoyés à l'évaluateur : prompt système rempli (+ bloc examen), puis consigne."""
    placement = ctx.session_type == "examen_placement"
    system = render(
        load_block(PROMPT_FILE, HEADING_SYSTEM),
        tipo_sesion=ctx.session_type,
        # Au placement, il n'y a pas encore de niveau : c'est ce que l'examen doit trouver.
        nivel_objetivo="no aplica (examen de placement)" if placement else ctx.target_level,
        nivel_actual="desconocido (examen de placement)" if placement else ctx.current_level,
        historial=format_history(ctx.history),
        transcripcion=format_transcript(ctx.transcript, ctx.sections),
        errores=format_errors(ctx.errors),
        metricas=ctx.metrics.to_prompt_json(),
        mision=ctx.mission or "ninguna",
    )
    if ctx.is_exam:
        system += "\n\n" + load_block(PROMPT_FILE, HEADING_EXAM)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "Evalúa la sesión y devuelve únicamente el JSON."},
    ]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def check_output(output: EvaluatorOutput, *, exam: bool) -> list[str]:
    """Problèmes d'une sortie déjà conforme au schéma (liste vide = sortie acceptable)."""
    problems: list[str] = []
    skills = [c.skill for c in output.competencias]
    if sorted(skills) != sorted(SKILLS):
        problems.append(
            "las 6 competencias deben ser distintas: "
            + ", ".join(SKILLS)
            + f" (recibido: {', '.join(skills)})"
        )
    if exam:
        ids = [s.id for s in output.secciones or []]
        if sorted(ids) != sorted(EXAM_SECTIONS):
            problems.append(
                "en un examen, 'secciones' debe tener exactamente las 5 secciones "
                + ", ".join(EXAM_SECTIONS)
            )
    return problems


# ---------------------------------------------------------------------------
# Appels
# ---------------------------------------------------------------------------


def _options(messages: Sequence[ChatMessage], temperature: float) -> dict[str, Any]:
    """Options d'Ollama. `num_ctx` est dimensionné sur la taille du prompt : la valeur par
    défaut d'Ollama (2048 ou 4096 jetons) tronquerait les transcriptions d'examen."""
    chars = sum(len(m["content"]) for m in messages)
    needed = chars // 3 + 3000  # ~3 caractères par jeton en espagnol, + la réponse
    num_ctx = min(32768, max(8192, -(-needed // 4096) * 4096))
    return {"temperature": temperature, "num_ctx": num_ctx}


THINKING_MODEL_PREFIXES = ("qwen3",)


def default_think(model: str) -> bool | None:
    """Valeur de `think` à envoyer à Ollama pour ce modèle.

    Qwen3 « réfléchit » par défaut et ignore la consigne `/no_think` quand la sortie JSON est
    forcée : environ 670 s par appel contre environ 60 s avec `think: false` (mesuré sur b1).
    Pour les autres modèles, rien n'est envoyé (None).
    """
    return False if model.startswith(THINKING_MODEL_PREFIXES) else None


async def evaluate_session(
    llm: LLMClient,
    ctx: EvaluationContext,
    *,
    settings: Settings | None = None,
    model: str | None = None,
    think: bool | None = None,
) -> EvaluatorOutput:
    """Appelle l'évaluateur et renvoie une sortie validée (une nouvelle tentative au plus).

    `think` : None = valeur par défaut du modèle (`default_think`), sinon envoyé tel quel.
    """
    chosen = model or (settings or get_settings()).model_evaluator
    think = default_think(chosen) if think is None else think
    messages = build_messages(ctx)
    options = _options(messages, GRADING_TEMPERATURE)
    last_problem = ""
    for _attempt in range(MAX_ATTEMPTS):
        attempt_messages = messages
        if last_problem:
            # Nouvelle tentative : on signale l'erreur précédente au modèle.
            attempt_messages = [
                *messages,
                {
                    "role": "user",
                    "content": "Tu respuesta anterior no era válida: "
                    f"{last_problem[:500]}. Corrígela y devuelve solo el JSON completo.",
                },
            ]
        try:
            output = await llm.chat_json(
                attempt_messages,
                EvaluatorOutput,
                model=chosen,
                options=options,
                schema=evaluator_schema(),
                think=think,
            )
        except LLMError as exc:
            last_problem = str(exc)
            continue
        problems = check_output(output, exam=ctx.is_exam)
        if not problems:
            return output
        last_problem = "; ".join(problems)
    raise EvaluatorError(
        f"Sortie de l'évaluateur invalide après {MAX_ATTEMPTS} essais : {last_problem}"
    )


# ---------------------------------------------------------------------------
# Mode `periodo`
# ---------------------------------------------------------------------------


PERIOD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["apreciacion_fr", "objetivo_fr"],
    "properties": {
        "apreciacion_fr": {"type": "string"},
        "objetivo_fr": {"type": "string"},
    },
}


@dataclass
class PeriodContext:
    """Données du bulletin de période. Les moyennes sont calculées en code (reports.py)."""

    period: str  # ex. « la semana del 14 al 20 de diciembre »
    name: str
    averages: Mapping[str, float]
    previous_averages: Mapping[str, float] | None
    sessions: int
    streak_days: int
    persistent_errors: Sequence[str]
    overcome_errors: Sequence[str]


def build_period_messages(ctx: PeriodContext) -> list[ChatMessage]:
    def dump(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    system = render(
        load_block(PROMPT_FILE, HEADING_PERIOD),
        periodo=ctx.period,
        nombre=ctx.name,
        medias_periodo="medias del periodo: " + dump(dict(ctx.averages)),
        medias_periodo_anterior="medias del periodo anterior: "
        + (dump(dict(ctx.previous_averages)) if ctx.previous_averages else "sin datos"),
        sesiones=f"sesiones: {ctx.sessions}, racha: {ctx.streak_days} días",
        errores_persistentes="errores persistentes: " + dump(list(ctx.persistent_errors)),
        errores_superados="errores superados: " + dump(list(ctx.overcome_errors)),
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "Escribe el boletín y devuelve únicamente el JSON."},
    ]


async def evaluate_period(
    llm: LLMClient,
    ctx: PeriodContext,
    *,
    settings: Settings | None = None,
    model: str | None = None,
) -> EvaluatorPeriodOutput:
    """Appréciation du bulletin de période (une nouvelle tentative si la sortie est invalide)."""
    chosen = model or (settings or get_settings()).model_evaluator
    messages = build_period_messages(ctx)
    last_problem = ""
    for _attempt in range(MAX_ATTEMPTS):
        try:
            output = await llm.chat_json(
                messages,
                EvaluatorPeriodOutput,
                model=chosen,
                options={"temperature": PERIOD_TEMPERATURE},
                schema=PERIOD_SCHEMA,
                think=default_think(chosen),
            )
        except LLMError as exc:
            last_problem = str(exc)
            continue
        if output.apreciacion_fr.strip() and output.objetivo_fr.strip():
            return output
        last_problem = "textes vides"
    raise EvaluatorError(
        f"Bulletin de période invalide après {MAX_ATTEMPTS} essais : {last_problem}"
    )
