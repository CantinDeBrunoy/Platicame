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
from pipecat.frames.frames import TranscriptionFrame, VADUserStoppedSpeakingFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMAssistantAggregator,
    LLMAssistantAggregatorParams,
    LLMUserAggregator,
    LLMUserAggregatorParams,
)
from pipecat.turns.user_stop import TurnAnalyzerUserTurnStopStrategy

from app.voice.services import TurnTranscriptionFrame
from app.voice.text import looks_unfinished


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
