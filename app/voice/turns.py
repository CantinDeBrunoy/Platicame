"""Tours de parole d'un apprenant : une intervention complète = un tour.

Deux pièces s'ajoutent à Pipecat :
- `TurnUserAggregator` : l'agrégateur de l'élève remplace la transcription du tour à chaque
  `TurnTranscriptionFrame` (Whisper retranscrit le tour entier) au lieu de concaténer les
  morceaux ;
- `LearnerTurnStopStrategy` : Smart Turn + patience par niveau, plus un délai
  d'hésitation quand la transcription montre une phrase en suspens (« Y... », « porque »).
  Au test humain, Smart Turn jugeait presque toutes les phrases de l'apprenant
  inachevées ; à l'inverse, un « Y... » suivi d'une longue pause clôturait le tour.

Ces classes s'appuient sur des attributs internes de Pipecat 1.18 (`_aggregation`,
`_text`, `_turn_complete`…) : la version est bornée à `<2` dans pyproject.toml.
"""

import asyncio
import time

from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMAssistantAggregator,
    LLMAssistantAggregatorParams,
    LLMUserAggregator,
    LLMUserAggregatorParams,
)
from pipecat.turns.user_start import (
    TranscriptionUserTurnStartStrategy,
    VADUserTurnStartStrategy,
)
from pipecat.turns.user_stop import TurnAnalyzerUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from app.voice.services import TurnTranscriptionFrame
from app.voice.text import UNCLEAR_MARKER, looks_unfinished, strip_markers


class TurnUserAggregator(LLMUserAggregator):
    """Agrégateur de l'élève : une transcription du tour entier remplace les précédentes."""

    async def _handle_transcription(self, frame: TranscriptionFrame):
        if isinstance(frame, TurnTranscriptionFrame) and frame.text.strip():
            self._aggregation = []
        await super()._handle_transcription(frame)


def build_aggregators(
    context: LLMContext, user_params: LLMUserAggregatorParams
) -> tuple[TurnUserAggregator, LLMAssistantAggregator]:
    """Équivalent de `LLMContextAggregatorPair`, avec l'agrégateur de tour de l'élève."""
    user = TurnUserAggregator(context, params=user_params, _realtime_service_mode=None)
    assistant = LLMAssistantAggregator(
        context,
        params=LLMAssistantAggregatorParams(),
        _realtime_service_mode=None,
        _paired_user_aggregator=user,
    )
    return user, assistant


class LearnerTurnStopStrategy(TurnAnalyzerUserTurnStopStrategy):
    """Fin de tour Smart Turn, avec un délai supplémentaire pour les phrases en suspens.

    Quand Smart Turn (ou son délai de silence maximal) conclut à la fin du tour mais que la
    transcription se termine par une hésitation, on attend jusqu'à `hesitation_secs` de
    silence depuis la fin de la parole. Si l'élève reprend, le délai est annulé et le tour
    continue.
    """

    def __init__(self, *, hesitation_secs: float, **kwargs):
        super().__init__(**kwargs)
        self._hesitation_secs = hesitation_secs
        self._speech_end: float | None = None
        self._hesitation_task: asyncio.Task | None = None
        self._hesitation_done = False

    async def _handle_vad_user_stopped_speaking(self, frame: VADUserStoppedSpeakingFrame):
        self._speech_end = time.time() - frame.stop_secs
        await super()._handle_vad_user_stopped_speaking(frame)

    async def _discard_pending_end_of_turn(self):
        await super()._discard_pending_end_of_turn()
        self._hesitation_done = False
        task, self._hesitation_task = self._hesitation_task, None
        if task:
            await self.task_manager.cancel_task(task)

    async def _maybe_report_user_turn_stopped(self):
        if (
            self._turn_complete
            and self._text
            and not self._hesitation_done
            and looks_unfinished(self._text)
        ):
            if self._hesitation_task is not None:
                return
            speech_end = self._speech_end or time.time()
            wait = speech_end + self._hesitation_secs - time.time()
            if wait > 0:
                logger.debug(f"Phrase en suspens [{self._text}] : attente de {wait:.1f} s")
                self._hesitation_task = self.task_manager.create_task(
                    self._hesitation_wait(wait), f"{self}::_hesitation_wait"
                )
                return
        await super()._maybe_report_user_turn_stopped()

    async def _hesitation_wait(self, wait: float):
        try:
            await asyncio.sleep(wait)
        except asyncio.CancelledError:
            return
        self._hesitation_task = None
        self._hesitation_done = True
        await self._maybe_report_user_turn_stopped()


class QuietBotVADStartStrategy(VADUserTurnStartStrategy):
    """Ouvre le tour de l'élève à la voix, mais seulement quand Profe se tait.

    Pendant que Profe parle, un bruit (toux, porte, écho) déclenchait le VAD, coupait
    Profe, puis le segment était jeté comme fantôme : Profe restait muet. Dans ce cas,
    c'est la transcription de vrais mots (`TranscriptionUserTurnStartStrategy`) qui
    ouvre le tour et interrompt Profe.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._bot_speaking = False

    async def process_frame(self, frame: Frame):
        if isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False
        elif isinstance(frame, VADUserStartedSpeakingFrame) and self._bot_speaking:
            logger.debug("Voix pendant que Profe parle : on attend des mots pour l'interrompre")
            return None
        return await super().process_frame(frame)


def learner_turn_strategies(turn_stop: LearnerTurnStopStrategy) -> UserTurnStrategies:
    """Stratégies de tour de l'élève : voix (Profe silencieux) ou mots transcrits."""
    return UserTurnStrategies(
        start=[QuietBotVADStartStrategy(), TranscriptionUserTurnStartStrategy()],
        stop=[turn_stop],
    )


class IdleReprompter:
    """Compte les relances de Profe quand l'élève se tait, pour ne pas relancer sans fin."""

    def __init__(self, max_in_a_row: int):
        self.max_in_a_row = max_in_a_row
        self.in_a_row = 0

    def should_reprompt(self) -> bool:
        """Vrai si Profe peut encore relancer ; compte la relance."""
        if self.in_a_row >= self.max_in_a_row:
            return False
        self.in_a_row += 1
        return True

    def turn_ended(self, text: str) -> None:
        """Fin d'un tour de l'élève : le compte repart de zéro s'il a vraiment dit quelque chose.

        Un bruit peut ouvrir un tour puis être jeté comme fantôme (tour vide) ou finir
        en `[INAUDIBLE]` : ce n'est pas une réponse, le compte continue.
        """
        text = text.strip()
        if text and text != UNCLEAR_MARKER:
            self.in_a_row = 0


def strip_markers_from_last_reply(context: LLMContext) -> None:
    """Retire les marqueurs recopiés de la dernière réplique de Profe gardée dans le contexte.

    Sinon le modèle voit ses propres « [INAUDIBLE] Perdona… » et les recopie de plus belle.
    """
    messages = context.get_messages()
    if messages and messages[-1].get("role") == "assistant":
        content = messages[-1].get("content")
        if isinstance(content, str):
            messages[-1]["content"] = strip_markers(content)
