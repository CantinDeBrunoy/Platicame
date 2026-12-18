"""L'appel avec Profe : pipeline Pipecat temps réel sur WebRTC (SmallWebRTC).

Chaîne : micro (WebRTC) → Silero VAD → Whisper (tour entier, voir turn_audio.py) →
agrégateur (Smart Turn + patience d'hésitation, voir turns.py) → tuteur (Ollama, en flux)
→ Kokoro/Piper (phrase par phrase) → haut-parleur (WebRTC).

Les LiveEvent (state, transcript, latency) partent vers l'interface comme messages serveur
RTVI (`{"label": "rtvi-ai", "type": "server-message", "data": <LiveEvent>}`), ce que le
client JS de Pipecat expose via `onServerMessage`.

Point d'accroche du correcteur (T03), à brancher à l'intégration :
- `CallSession.utterance_hooks` : fonctions async appelées, sans bloquer l'appel, avec chaque
  intervention finale de l'élève (`UserUtterance` : texte, turn_index, contexte) ;
- `CallSession.events` : file asynchrone de LiveEvent envoyés tels quels à l'interface. Le
  correcteur y dépose ses `CorrectionEvent`.
"""

import asyncio
import time
from collections.abc import Iterable

from loguru import logger
from pipecat.audio.turn.smart_turn.base_smart_turn import SmartTurnParams
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    EndFrame,
    LLMMessagesAppendFrame,
    LLMRunFrame,
    TranscriptionFrame,
    TTSTextFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMUserAggregatorParams
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.ollama.llm import OLLamaLLMService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from app.shared.types import CallEndedEvent, LiveEvent
from app.voice.config import CallConfig
from app.voice.events import CallEventTracker, UserUtterance, UtteranceHook, to_wire
from app.voice.services import PlaticameWhisperSTT, TurnTranscriptionFrame, create_tts
from app.voice.text import UNCLEAR_MARKER, strip_markers, whisper_prompt
from app.voice.turns import (
    IdleReprompter,
    LearnerTurnStopStrategy,
    build_aggregators,
    learner_turn_strategies,
    strip_markers_from_last_reply,
)

# Message qui déclenche le salut de Profe au décroché (voir prompts/04_tutor.md).
CALL_START_MARKER = "[INICIO DE LLAMADA]"
HELP_MARKER = "[AYUDA]"
SILENCE_MARKER = "[SILENCIO]"
TICK_PERIOD_S = 0.1


class CallSession:
    """État d'un appel : file d'événements vers l'interface, points d'accroche, tracker."""

    def __init__(
        self,
        call_config: CallConfig,
        *,
        session_id: str,
        utterance_hooks: Iterable[UtteranceHook] = (),
    ) -> None:
        self.config = call_config
        self.session_id = session_id
        self.events: asyncio.Queue[LiveEvent] = asyncio.Queue()
        self.utterance_hooks: list[UtteranceHook] = list(utterance_hooks)
        self.tracker = CallEventTracker()
        self._hook_tasks: set[asyncio.Task] = set()

    def publish(self, events: Iterable[LiveEvent]) -> None:
        """Dépose des LiveEvent dans la file d'envoi vers l'interface."""
        for event in events:
            self.events.put_nowait(event)

    def dispatch_utterance(self, utterance: UserUtterance | None) -> None:
        """Transmet une intervention de l'élève aux points d'accroche, en tâche de fond."""
        if utterance is None:
            return
        for hook in self.utterance_hooks:
            task = asyncio.create_task(self._run_hook(hook, utterance))
            self._hook_tasks.add(task)
            task.add_done_callback(self._hook_tasks.discard)

    @staticmethod
    async def _run_hook(hook: UtteranceHook, utterance: UserUtterance) -> None:
        try:
            await hook(utterance)
        except Exception:  # le correcteur ne doit jamais faire tomber l'appel
            logger.exception("Point d'accroche « intervention de l'élève » en échec")


class LiveEventObserver(BaseObserver):
    """Traduit les trames Pipecat en signaux pour CallEventTracker."""

    def __init__(self, session: CallSession) -> None:
        super().__init__(observe_every_push=False)
        self._session = session

    async def on_push_frame(self, data: FramePushed) -> None:
        frame, now, tracker = data.frame, time.monotonic(), self._session.tracker
        events: list[LiveEvent] = []
        if isinstance(frame, VADUserStartedSpeakingFrame):
            events = tracker.user_started_speaking(now)
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            events = tracker.user_paused(now, frame.stop_secs)
        elif isinstance(frame, TranscriptionFrame):
            replace = isinstance(frame, TurnTranscriptionFrame)
            text = "…" if frame.text == UNCLEAR_MARKER else frame.text
            events = tracker.user_transcript(text, replace=replace)
        elif isinstance(frame, TTSTextFrame):
            events = tracker.bot_text(strip_markers(frame.text))
        elif data.direction == FrameDirection.DOWNSTREAM:
            # La sortie pousse ces trames dans les deux sens : on n'en compte qu'une.
            if isinstance(frame, BotStartedSpeakingFrame):
                events = tracker.bot_started_speaking(now)
            elif isinstance(frame, BotStoppedSpeakingFrame):
                events = tracker.bot_stopped_speaking(now)
        self._session.publish(events)


def build_call_task(
    connection: SmallWebRTCConnection, session: CallSession
) -> tuple[PipelineTask, list[asyncio.Task]]:
    """Monte le pipeline d'un appel. Charge Whisper et la synthèse vocale (cache).

    Renvoie la tâche Pipecat et la liste (remplie au décroché) des tâches de fond à
    annuler en fin d'appel."""
    config = session.config
    voice = config.voice

    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    )
    vad = VADProcessor(
        vad_analyzer=SileroVADAnalyzer(
            params=VADParams(
                confidence=voice.vad_confidence,
                start_secs=voice.vad_start_secs,
                stop_secs=config.patience.vad_stop_secs,
                min_volume=voice.vad_min_volume,
            )
        )
    )
    stt = PlaticameWhisperSTT(voice=voice, prompt=whisper_prompt(config.student_name, config.topic))
    llm = OLLamaLLMService(
        base_url=f"{config.ollama_base_url}/v1",
        settings=OLLamaLLMService.Settings(
            model=config.tutor_model,
            temperature=voice.tutor_temperature,
            max_tokens=voice.tutor_max_tokens,
        ),
    )
    tts = create_tts(voice, config.tts_speed)

    context = LLMContext(
        messages=[
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": CALL_START_MARKER},
        ]
    )
    turn_stop = LearnerTurnStopStrategy(
        turn_analyzer=LocalSmartTurnAnalyzerV3(
            params=SmartTurnParams(stop_secs=config.patience.max_silence_secs)
        ),
        hesitation_secs=config.patience.hesitation_secs,
    )
    user_agg, assistant_agg = build_aggregators(
        context,
        LLMUserAggregatorParams(
            user_turn_strategies=learner_turn_strategies(turn_stop),
            user_idle_timeout=voice.idle_reprompt_secs,
        ),
    )

    pipeline = Pipeline(
        [transport.input(), vad, stt, user_agg, llm, tts, transport.output(), assistant_agg]
    )
    task = PipelineTask(
        pipeline,
        params=PipelineParams(enable_metrics=True, audio_out_sample_rate=24000),
        observers=[LiveEventObserver(session)],
        idle_timeout_secs=None,
    )
    background: list[asyncio.Task] = []
    reprompter = IdleReprompter(voice.idle_reprompt_max)
    _wire_events(task, transport, session, user_agg, assistant_agg, background, reprompter)
    return task, background


async def run_call(connection: SmallWebRTCConnection, session: CallSession) -> None:
    """Déroule un appel complet, du décroché au raccroché.

    La connexion WebRTC est toujours fermée à la fin, même si le montage du pipeline
    échoue (Kokoro absent, mémoire de la carte…) : sinon elle resterait enregistrée et
    chaque offre suivante serait refusée (un seul appel à la fois).
    """
    background: list[asyncio.Task] = []
    try:
        task, background = build_call_task(connection, session)
        await PipelineRunner(handle_sigint=False).run(task)
    except Exception:
        logger.exception(f"Appel {session.session_id} interrompu par une erreur")
    finally:
        for job in background:
            job.cancel()
        try:
            await connection.disconnect()
        except Exception:  # déjà fermée : rien à faire
            logger.debug("Connexion WebRTC déjà fermée")
        logger.info(
            f"Appel {session.session_id} terminé ; latences (ms) : {session.tracker.latencies_ms}"
        )


def _wire_events(
    task,
    transport,
    session: CallSession,
    user_agg,
    assistant_agg,
    background: list,
    reprompter: IdleReprompter,
) -> None:
    """Branche les événements de l'appel : salut, fin de tour, aide, raccrocher, envoi."""
    tracker = session.tracker

    async def send_loop() -> None:
        while True:
            event = await session.events.get()
            try:
                await task.rtvi.send_server_message(to_wire(event))
            except Exception:
                logger.exception("Envoi d'un LiveEvent impossible")

    async def tick_loop() -> None:
        while True:
            await asyncio.sleep(TICK_PERIOD_S)
            session.publish(tracker.tick(time.monotonic()))

    @task.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi):
        background.append(asyncio.create_task(send_loop()))
        background.append(asyncio.create_task(tick_loop()))
        session.publish(tracker.call_started())
        await task.queue_frames([LLMRunFrame()])  # Profe décroche et salue

    @task.rtvi.event_handler("on_client_message")
    async def on_client_message(rtvi, message):
        if message.type == "help_request":
            await task.queue_frames(
                [
                    LLMMessagesAppendFrame(
                        messages=[{"role": "user", "content": HELP_MARKER}], run_llm=True
                    )
                ]
            )
        elif message.type == "hang_up":
            await rtvi.send_server_message(
                to_wire(CallEndedEvent(session_id=session.session_id, report_ready=False))
            )
            await task.queue_frame(EndFrame())
        elif message.type == "toggle_subtitles":
            pass  # les sous-titres sont gérés par l'interface

    @user_agg.event_handler("on_user_turn_idle")
    async def on_user_turn_idle(aggregator):
        if reprompter.should_reprompt():
            logger.info("L'élève se tait : Profe relance doucement")
            await task.queue_frames(
                [
                    LLMMessagesAppendFrame(
                        messages=[{"role": "user", "content": SILENCE_MARKER}], run_llm=True
                    )
                ]
            )

    @user_agg.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(aggregator, strategy, message):
        unclear = message.content.strip() == UNCLEAR_MARKER
        reprompter.turn_ended(message.content)
        text = "…" if unclear else message.content  # sous-titre ; rien pour le correcteur
        events, utterance = tracker.user_turn_ended(time.monotonic(), text)
        session.publish(events)
        session.dispatch_utterance(None if unclear else utterance)

    @assistant_agg.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message):
        strip_markers_from_last_reply(aggregator.context)
        session.publish(tracker.bot_turn_ended(strip_markers(message.content or "")))

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await task.cancel()
