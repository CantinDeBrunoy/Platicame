"""Service correcteur : analyse une intervention de l'élève et renvoie des ErrorItem fiables.

Chaîne (prompts/05_corrector.md) :
1. LanguageTool sur la phrase, filtré pour ne garder que la grammaire ;
2. LLM correcteur (prompt « Prompt système », sortie JSON validée par CorrectorOutput) ;
3. garde-fous : `original` retrouvé dans la phrase, doublons dans l'appel, correction
   revérifiée par LanguageTool (sinon « douteuse », pas affichée en direct).

Sans LanguageTool, le service fonctionne en mode dégradé (avertissement dans les journaux) :
pas de suggestions dans le prompt et pas de revérification des corrections.
"""

import json
import logging
import time
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from app.config import Settings, get_settings
from app.corrector.filters import filter_grammar, find_fragment, format_for_prompt, normalize
from app.corrector.languagetool import GrammarChecker, LanguageToolError, LTMatch
from app.corrector.spain import reclassify_spain_form
from app.llm.ollama import ChatMessage, LLMClient, LLMError
from app.prompts import load_block, render
from app.shared.types import CorrectorError, CorrectorOutput, ErrorCategory, ErrorItem

logger = logging.getLogger(__name__)

PROMPT_FILE = "05_corrector.md"
PROMPT_HEADING = "Prompt système"
SCHEMA_HEADING = "Schéma JSON de sortie"
DEFAULT_ACCENT = "latinoamericano neutro"
USER_INSTRUCTION = "Analiza la intervención del alumno y devuelve el JSON."
NO_CONTEXT = "(sin contexto)"


class RejectReason(StrEnum):
    """Raison pour laquelle une erreur proposée par le LLM n'est pas gardée."""

    NOT_IN_SENTENCE = "not_in_sentence"  # `original` introuvable dans la phrase
    NO_CHANGE = "no_change"  # `correction` identique à `original` à l'oral
    DUPLICATE_IN_TURN = "duplicate_in_turn"  # même erreur deux fois dans la même réponse


@dataclass(frozen=True)
class Rejected:
    """Erreur proposée par le LLM puis écartée par un garde-fou."""

    error: CorrectorError
    reason: RejectReason


@dataclass
class CorrectionResult:
    """Résultat de l'analyse d'une intervention.

    - `errors` : cartes à envoyer en direct à l'interface (événements `correction`) ;
    - `duplicates` : erreurs déjà sorties dans l'appel (pas de nouvelle carte, compteur +1) ;
    - `doubtful` : correction signalée par LanguageTool, pas affichée, revue par l'évaluateur ;
    - `beyond_level_ids` : ids des erreurs dont la forme correcte dépasse le niveau visé.
    """

    errors: list[ErrorItem] = field(default_factory=list)
    duplicates: list[ErrorItem] = field(default_factory=list)
    doubtful: list[ErrorItem] = field(default_factory=list)
    good_points: list[str] = field(default_factory=list)
    beyond_level_ids: set[str] = field(default_factory=set)
    rejected: list[Rejected] = field(default_factory=list)
    languagetool_available: bool = True
    llm_failed: bool = False
    latency_s: float = 0.0
    languagetool_latency_s: float = 0.0

    @property
    def all_errors(self) -> list[ErrorItem]:
        """Toutes les erreurs gardées (affichées, doublons et douteuses)."""
        return [*self.errors, *self.duplicates, *self.doubtful]


def error_key(original: str, category: ErrorCategory | str) -> tuple[str, str]:
    """Clé d'une erreur pour repérer les doublons : `original` normalisé et catégorie."""
    return normalize(original), str(category)


class CallErrorTracker:
    """Mémoire des erreurs d'un appel, pour ne pas renvoyer deux fois la même carte."""

    def __init__(self) -> None:
        self.counts: Counter[tuple[str, str]] = Counter()

    def seen(self, original: str, category: ErrorCategory | str) -> bool:
        return error_key(original, category) in self.counts

    def record(self, original: str, category: ErrorCategory | str) -> int:
        """Compte une occurrence et renvoie le nombre total d'occurrences dans l'appel."""
        key = error_key(original, category)
        self.counts[key] += 1
        return self.counts[key]

    def count(self, original: str, category: ErrorCategory | str) -> int:
        return self.counts[error_key(original, category)]


def _new_id() -> str:
    return uuid.uuid4().hex


class CorrectorService:
    """Correcteur en temps réel. Une instance pour toute l'application ; l'état propre à un
    appel (les doublons) est dans un CallErrorTracker passé à `analyze`."""

    def __init__(
        self,
        llm: LLMClient,
        languagetool: GrammarChecker | None = None,
        *,
        model: str | None = None,
        settings: Settings | None = None,
        accent: str = DEFAULT_ACCENT,
        id_factory: Callable[[], str] = _new_id,
    ) -> None:
        settings = settings or get_settings()
        self.llm = llm
        self.languagetool = languagetool
        self.model = model or settings.model_corrector
        self.accent = accent
        self.id_factory = id_factory
        self.template = load_block(PROMPT_FILE, PROMPT_HEADING)
        self.schema = json.loads(load_block(PROMPT_FILE, SCHEMA_HEADING))
        self._warned_degraded = False
        if languagetool is None:
            self._warn_degraded("aucun client LanguageTool configuré")

    def _warn_degraded(self, reason: str) -> None:
        if not self._warned_degraded:
            logger.warning(
                "Correcteur en mode dégradé (%s) : pas de suggestions LanguageTool ni de "
                "revérification des corrections.",
                reason,
            )
            self._warned_degraded = True

    async def _languagetool_check(self, text: str) -> list[LTMatch] | None:
        """Remarques de grammaire de LanguageTool sur `text`, ou None s'il est indisponible."""
        if self.languagetool is None:
            return None
        try:
            matches = await self.languagetool.check(text)
        except LanguageToolError as exc:
            self._warn_degraded(str(exc))
            return None
        if self._warned_degraded:
            logger.info("LanguageTool répond de nouveau.")
            self._warned_degraded = False
        return filter_grammar(matches, text)

    def build_messages(
        self, sentence: str, *, level: str, context: str, languagetool_text: str
    ) -> list[ChatMessage]:
        """Construit les messages envoyés au LLM."""
        system = render(
            self.template,
            nivel=level,
            acento=self.accent,
            contexto=context.strip() or NO_CONTEXT,
            frase=sentence.strip(),
            languagetool=languagetool_text,
        )
        user = USER_INSTRUCTION
        # qwen3 « réfléchit » par défaut, ce qui coûte plusieurs secondes : on le désactive.
        if self.model.startswith("qwen3"):
            user += " /no_think"
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    async def analyze(
        self,
        sentence: str,
        *,
        level: str,
        turn_index: int,
        context: str = "",
        tracker: CallErrorTracker | None = None,
    ) -> CorrectionResult:
        """Analyse une intervention de l'élève. Ne lève pas d'exception sur une panne du LLM ou
        de LanguageTool : le résultat est alors vide (`llm_failed`) ou dégradé."""
        started = time.perf_counter()
        result = CorrectionResult()
        if not sentence.strip():
            return result  # rien à analyser : ni LanguageTool ni LLM

        lt_started = time.perf_counter()
        lt_matches = await self._languagetool_check(sentence)
        result.languagetool_latency_s = time.perf_counter() - lt_started
        result.languagetool_available = lt_matches is not None
        lt_text = (
            format_for_prompt(lt_matches, sentence)
            if lt_matches is not None
            else "(LanguageTool no disponible)"
        )

        messages = self.build_messages(
            sentence, level=level, context=context, languagetool_text=lt_text
        )
        try:
            output = await self.llm.chat_json(
                messages,
                CorrectorOutput,
                model=self.model,
                options={"temperature": 0},
                schema=self.schema,
            )
        except LLMError as exc:
            logger.error("Correcteur : échec du LLM sur « %s » : %s", sentence, exc)
            result.llm_failed = True
            result.latency_s = time.perf_counter() - started
            return result

        result.good_points = list(output.goodPoints)
        # LanguageTool en panne (ou trop lent) pour la phrase : on ne le rappelle pas pour
        # revérifier chaque correction, ce qui ralentirait l'analyse pour rien.
        await self._apply_guards(
            output, sentence, turn_index, tracker, result, recheck=lt_matches is not None
        )
        result.latency_s = time.perf_counter() - started
        return result

    async def _apply_guards(
        self,
        output: CorrectorOutput,
        sentence: str,
        turn_index: int,
        tracker: CallErrorTracker | None,
        result: CorrectionResult,
        *,
        recheck: bool = True,
    ) -> None:
        seen_in_turn: set[tuple[str, str]] = set()
        for error in output.errors:
            # Une forme d'Espagne n'est jamais une faute : reclassée en note, gravité 1.
            error = reclassify_spain_form(error, sentence)
            span = find_fragment(error.original, sentence)
            if span is None:
                result.rejected.append(Rejected(error, RejectReason.NOT_IN_SENTENCE))
                continue
            # Choix assumé : une correction qui ne change qu'un accent écrit est rejetée, car
            # Whisper place mal les accents. Revers : une vraie faute audible qui ne se voit
            # qu'à l'accent (« trabajo » au lieu de « trabajó », présent au lieu de passé) est
            # perdue. La précision passe avant le rappel (une fausse correction apprend une faute).
            if normalize(error.original) == normalize(error.correction):
                result.rejected.append(Rejected(error, RejectReason.NO_CHANGE))
                continue
            key = error_key(error.original, error.category)
            if key in seen_in_turn:
                result.rejected.append(Rejected(error, RejectReason.DUPLICATE_IN_TURN))
                continue
            seen_in_turn.add(key)

            item = self._to_item(error, sentence, span, turn_index)
            if error.beyondLevel:
                result.beyond_level_ids.add(item.id)

            already_seen = tracker is not None and tracker.seen(error.original, error.category)
            if tracker is not None:
                tracker.record(error.original, error.category)
            if already_seen:
                result.duplicates.append(item)
                continue
            doubtful = (
                await self._correction_is_doubtful(sentence, span, error.correction)
                if recheck
                else None
            )
            if doubtful is None:
                recheck = False  # LanguageTool indisponible : plus de revérification ici
            if doubtful:
                result.doubtful.append(item)
            else:
                result.errors.append(item)

    def _to_item(
        self, error: CorrectorError, sentence: str, span: tuple[int, int], turn_index: int
    ) -> ErrorItem:
        # `original` est repris tel qu'il figure dans la phrase transcrite. La gravité 1 des
        # formes d'Espagne est fixée par reclassify_spain_form.
        return ErrorItem(
            id=self.id_factory(),
            original=sentence[span[0] : span[1]],
            correction=error.correction.strip(),
            explanation_fr=error.explanationFr.strip(),
            category=error.category,
            severity=error.severity,
            turn_index=turn_index,
        )

    async def _correction_is_doubtful(
        self, sentence: str, span: tuple[int, int], correction: str
    ) -> bool | None:
        """Remet la correction dans la phrase et la repasse dans LanguageTool : elle est douteuse
        si une règle de grammaire touche le passage corrigé. Renvoie None si LanguageTool est
        indisponible : on ne peut pas vérifier, la correction est gardée."""
        corrected = sentence[: span[0]] + correction.strip() + sentence[span[1] :]
        matches = await self._languagetool_check(corrected)
        if matches is None:
            return None
        start, end = span[0], span[0] + len(correction.strip())
        return any(m.overlaps(start, end) for m in matches)
