"""Juge de l'escalier adaptatif : classe une réplique de l'élève par rapport au niveau estimé.

Deux étages :
1. des règles en code, sans appel au LLM : réplique vide ou de moins de 3 mots → `sin_datos` ;
   réplique surtout en français (au moins 3 mots, au moins la moitié en français) →
   `por_debajo` ;
2. sinon, un appel LLM court en JSON (prompt « Juge de l'escalier adaptatif » de
   `prompts/02_examinador.md`), avec quelques indicateurs calculés en code (temps verbaux,
   part de français, demandes d'aide ou de répétition). Le LLM ne connaît PAS le niveau estimé
   courant (sinon il s'y ancre et répond presque toujours « au niveau ») : il donne le niveau
   que montre la réplique, la quantité d'indices et s'il y a échec net. Le code en tire le
   verdict (`verdict_from_output`) :
   - `fracaso` → `por_debajo` ;
   - `evidencia` « baja » → `sin_datos` ;
   - niveau montré au-dessus du niveau estimé → `por_encima` ;
   - niveau montré au moins `CLEAR_GAP` sous-niveaux en dessous → `por_debajo` ;
   - sinon `al_nivel`.

Le juge ne lève jamais d'exception : en cas d'erreur du LLM, il renvoie `sin_datos` (le
niveau ne bouge pas) avec la raison.
"""

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from app.exam.prompt import judge_prompt
from app.exam.staircase import Verdict
from app.grading.metrics import TENSE_ORDER, detect_tenses, is_french_word, tokenize
from app.grading.scoring import SUB_LEVELS, level_to_index
from app.llm.ollama import LLMClient, LLMError
from app.shared.types import SUB_LEVEL_PATTERN, ExamSectionId

MIN_WORDS_TO_JUDGE = 3
FRENCH_RATIO_FAIL = 0.5
JUDGE_TEMPERATURE = 0.0
JUDGE_MAX_TOKENS = 120
# Délai propre au juge : au-delà, verdict `sin_datos`. Sans lui, un appel bloqué (vu en eval)
# attendrait les 120 s du client et retiendrait les verdicts suivants, appliqués dans l'ordre.
JUDGE_TIMEOUT_SEC = 15.0

# Demandes d'aide et de répétition (mêmes idées que app.grading.metrics, version courte).
_HELP_RE = re.compile(
    r"c[oó]mo se dice|qu[eé] significa|qu[eé] quiere decir|comment on dit|c'est quoi",
    re.IGNORECASE,
)
_REPEAT_RE = re.compile(
    r"no entiendo|no entend[ií]|no comprendo|puedes? repetir|repite|m[aá]s despacio|"
    r"otra vez,? por favor|je ne comprends pas|pardon\?",
    re.IGNORECASE,
)


def asks_help(text: str) -> bool:
    return bool(_HELP_RE.search(text))


def asks_repeat(text: str) -> bool:
    return bool(_REPEAT_RE.search(text))


CLEAR_GAP = 2  # sous-niveaux en dessous du niveau estimé pour compter un échec net


class JudgeOutput(BaseModel):
    """Sortie JSON du juge (prompt « Juge de l'escalier adaptatif »)."""

    nivel_mostrado: str = Field(pattern=SUB_LEVEL_PATTERN)
    evidencia: Literal["alta", "baja"]
    fracaso: bool
    motivo: str = ""


JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "nivel_mostrado": {"type": "string", "enum": list(SUB_LEVELS)},
        "evidencia": {"type": "string", "enum": ["alta", "baja"]},
        "fracaso": {"type": "boolean"},
        "motivo": {"type": "string"},
    },
    "required": ["nivel_mostrado", "evidencia", "fracaso", "motivo"],
}


def verdict_from_output(output: JudgeOutput, level: str) -> Verdict:
    """Verdict de l'escalier à partir de la sortie du juge et du niveau estimé courant."""
    if output.fracaso:
        return "por_debajo"
    if output.evidencia == "baja":
        return "sin_datos"
    gap = level_to_index(output.nivel_mostrado) - level_to_index(level)
    if gap > 0:
        return "por_encima"
    if gap <= -CLEAR_GAP:
        return "por_debajo"
    return "al_nivel"


@dataclass(frozen=True)
class JudgeRequest:
    """Ce que le juge reçoit : la réplique de l'élève et son contexte."""

    level: str  # niveau estimé au moment de la réplique
    section: ExamSectionId
    question: str  # dernière réplique de Profe
    answer: str  # réplique de l'élève
    turn_index: int  # indice de la réplique de l'élève dans la transcription


@dataclass(frozen=True)
class JudgeResult:
    verdict: Verdict
    reason: str
    source: str  # « codigo » (règle en code) ou « juez » (LLM)
    shown_level: str | None = None  # niveau montré selon le juge LLM


class Judge(Protocol):
    """Interface d'un juge (le LLM, ou un faux juge dans les tests)."""

    async def judge(self, request: JudgeRequest) -> JudgeResult: ...


def indicators(answer: str) -> dict[str, Any]:
    """Indicateurs calculés en code, donnés au juge."""
    tokens = tokenize(answer)
    french = sum(1 for t in tokens if is_french_word(t))
    tenses = detect_tenses(answer)
    return {
        "palabras": len(tokens),
        "tiempos_verbales": [t for t in TENSE_ORDER if t in tenses],
        "porcentaje_frances": round(100 * french / len(tokens), 1) if tokens else 0.0,
        "pide_ayuda": asks_help(answer),
        "pide_repeticion": asks_repeat(answer),
    }


def code_verdict(answer: str) -> JudgeResult | None:
    """Verdict décidé en code sans appeler le LLM, ou None s'il faut le LLM."""
    tokens = tokenize(answer)
    if len(tokens) < MIN_WORDS_TO_JUDGE:
        return JudgeResult("sin_datos", "réplique trop courte", "codigo")
    french = sum(1 for t in tokens if is_french_word(t))
    if french / len(tokens) >= FRENCH_RATIO_FAIL:
        return JudgeResult("por_debajo", "réplique surtout en français", "codigo")
    return None


class LlmJudge:
    """Juge par un appel LLM court en JSON (par défaut le modèle de l'examinateur).

    `options` doit garder le même `num_ctx` que l'examinateur quand c'est le même modèle :
    Ollama recharge le modèle à chaque changement de `num_ctx`.
    """

    def __init__(
        self,
        llm: LLMClient,
        *,
        model: str | None = None,
        options: dict[str, Any] | None = None,
        timeout_sec: float = JUDGE_TIMEOUT_SEC,
    ) -> None:
        self.llm = llm
        self.model = model
        self.timeout_sec = timeout_sec
        self.options = {"temperature": JUDGE_TEMPERATURE, "num_predict": JUDGE_MAX_TOKENS}
        self.options.update(options or {})

    async def judge(self, request: JudgeRequest) -> JudgeResult:
        decided = code_verdict(request.answer)
        if decided is not None:
            return decided
        system = judge_prompt(
            section=request.section,
            question=request.question.strip() or "(sin pregunta)",
            answer=request.answer.strip(),
            indicators=json.dumps(indicators(request.answer), ensure_ascii=False),
        )
        try:
            async with asyncio.timeout(self.timeout_sec):
                output = await self.llm.chat_json(
                    [
                        {"role": "system", "content": system},
                        {"role": "user", "content": "Devuelve solo el JSON."},
                    ],
                    JudgeOutput,
                    model=self.model,
                    options=self.options,
                    schema=JUDGE_SCHEMA,
                )
        except LLMError as exc:
            return JudgeResult("sin_datos", f"juge indisponible : {exc}"[:200], "juez")
        except TimeoutError:
            return JudgeResult("sin_datos", f"juge trop lent (> {self.timeout_sec:g} s)", "juez")
        verdict = verdict_from_output(output, request.level)
        reason = f"{output.nivel_mostrado}, evidencia {output.evidencia}"
        if output.fracaso:
            reason += ", fracaso"
        if output.motivo.strip():
            reason += f" : {output.motivo.strip()}"
        return JudgeResult(verdict, reason, "juez", output.nivel_mostrado)
