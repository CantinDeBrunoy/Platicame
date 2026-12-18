"""Tests du découpage en tours avec Pipecat (sans GPU : Whisper est remplacé par un faux)."""

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

# numpy et pipecat viennent du groupe `voice` : sans lui (venv `.[dev]` seul), on saute.
pytest.importorskip("numpy", reason="groupe de dépendances `voice` non installé")
pytest.importorskip("pipecat", reason="groupe de dépendances `voice` non installé")

import numpy as np  # noqa: E402
from pipecat.frames.frames import TranscriptionFrame, UserStoppedSpeakingFrame  # noqa: E402
from pipecat.processors.aggregators.llm_context import LLMContext  # noqa: E402
from pipecat.processors.aggregators.llm_response_universal import (  # noqa: E402
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection  # noqa: E402
from pipecat.utils.asyncio.task_manager import TaskManager  # noqa: E402

from app.voice import services  # noqa: E402
from app.voice.config import VoiceSettings  # noqa: E402
from app.voice.services import PlaticameWhisperSTT, TurnTranscriptionFrame  # noqa: E402
from app.voice.text import UNCLEAR_MARKER, whisper_prompt  # noqa: E402
from app.voice.turns import (  # noqa: E402
    IdleReprompter,
    LearnerTurnStopStrategy,
    QuietBotVADStartStrategy,
    build_aggregators,
    learner_turn_strategies,
    strip_markers_from_last_reply,
)

RATE = 16000


class FakeWhisper:
    """Faux faster-whisper : renvoie les réponses prévues et note ce qu'il reçoit."""

    def __init__(self, answers: list[tuple[str, float]]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[float, str]] = []

    def transcribe(self, audio, **kwargs):
        self.calls.append((len(audio) / RATE, kwargs["initial_prompt"]))
        text, logprob = self.answers.pop(0)
        segment = SimpleNamespace(text=text, avg_logprob=logprob, no_speech_prob=0.0)
        return iter([segment] if text else []), None


def speech(secs: float) -> bytes:
    t = np.arange(int(RATE * secs)) / RATE
    return (8000 * np.sin(2 * np.pi * 220 * t)).astype(np.int16).tobytes()


@pytest.fixture
def make_stt(monkeypatch):
    def factory(answers: list[tuple[str, float]], prompt: str | None = None):
        fake = FakeWhisper(answers)
        monkeypatch.setattr(services, "load_whisper", lambda voice: fake)
        stt = PlaticameWhisperSTT(voice=VoiceSettings(_env_file=None), prompt=prompt)
        return stt, fake

    return factory


async def transcribe(stt, pcm: bytes) -> list:
    return [frame async for frame in stt.run_stt(pcm) if frame is not None]


# -- point 1 : le tour entier est retranscrit ---------------------------------------------


async def test_each_segment_retranscribes_the_whole_turn(make_stt) -> None:
    stt, fake = make_stt(
        [("Me gusta mucho...", -0.2), ("Me gusta mucho... la comida mexicana.", -0.15)]
    )
    [first] = await transcribe(stt, speech(1.2))
    [second] = await transcribe(stt, speech(1.0))
    assert isinstance(second, TurnTranscriptionFrame)
    assert (first.text, second.text) == (
        "Me gusta mucho...",
        "Me gusta mucho... la comida mexicana.",
    )
    # Whisper a reçu 1,2 s puis 2,2 s : tout le tour, pas le seul dernier segment.
    assert [round(secs, 1) for secs, _ in fake.calls] == [1.2, 2.2]


async def test_turn_restarts_when_pipecat_ends_it(make_stt) -> None:
    stt, fake = make_stt([("Sí, claro.", -0.1), ("Ayer fui al cine.", -0.1)])
    await transcribe(stt, speech(1.2))
    await stt.process_frame(UserStoppedSpeakingFrame(), FrameDirection.UPSTREAM)
    [frame] = await transcribe(stt, speech(1.5))
    assert frame.text == "Ayer fui al cine."
    assert round(fake.calls[-1][0], 1) == 1.5


async def test_user_aggregator_keeps_only_the_latest_turn_transcript() -> None:
    user, _ = build_aggregators(LLMContext(), LLMUserAggregatorParams())
    for text in ("Me gusta", "Me gusta mucho la comida mexicana."):
        await user._handle_transcription(TurnTranscriptionFrame(text, "", "t"))
    assert user.aggregation_string() == "Me gusta mucho la comida mexicana."
    # Une transcription ordinaire s'ajoute toujours à la suite.
    await user._handle_transcription(TranscriptionFrame("y el cine", "", "t"))
    assert user.aggregation_string() == "Me gusta mucho la comida mexicana. y el cine"


def make_strategy(hesitation_secs: float):
    strategy = LearnerTurnStopStrategy(turn_analyzer=MagicMock(), hesitation_secs=hesitation_secs)
    strategy._task_manager = TaskManager(loop=asyncio.get_running_loop())
    reported: list[str] = []

    async def report(**kwargs) -> None:
        reported.append(strategy._text)

    strategy.report_user_turn_stopped = report
    return strategy, reported


def complete_turn(strategy, text: str) -> None:
    strategy._turn_complete = True
    strategy._transcript_finalized = True
    strategy._text = text
    strategy._speech_end = time.time()


async def test_finished_sentence_ends_the_turn_at_once() -> None:
    strategy, reported = make_strategy(0.3)
    complete_turn(strategy, "Trabajo en la informática.")
    await strategy._maybe_report_user_turn_stopped()
    assert reported == ["Trabajo en la informática."]


async def test_sentence_in_suspense_gets_more_time() -> None:
    strategy, reported = make_strategy(0.3)
    complete_turn(strategy, "Me gusta mucho...")
    await strategy._maybe_report_user_turn_stopped()
    assert reported == []
    await asyncio.sleep(0.45)
    assert reported == ["Me gusta mucho..."]


async def test_hesitation_wait_is_cancelled_when_the_learner_speaks_again() -> None:
    strategy, reported = make_strategy(0.3)
    complete_turn(strategy, "Y...")
    await strategy._maybe_report_user_turn_stopped()
    await strategy._discard_pending_end_of_turn()  # le VAD entend l'élève reprendre
    await asyncio.sleep(0.45)
    assert reported == []


# -- point 2 : segments fantômes -----------------------------------------------------------


async def test_isolated_ghost_segment_is_dropped(make_stt) -> None:
    stt, _ = make_stt([("¡Gracias!", -0.6), ("Ayer fui al cine.", -0.1)])
    stt._bot_speaking = True  # bruit pendant que Profe parle : ignoré
    assert await transcribe(stt, speech(0.4)) == []
    # Le fantôme ne reste pas dans l'audio du tour.
    [frame] = await transcribe(stt, speech(1.5))
    assert frame.text == "Ayer fui al cine."
    assert len(stt._turn.segments) == 1


async def test_short_real_answer_is_kept(make_stt) -> None:
    stt, _ = make_stt([("Sí, claro.", -0.2)])
    [frame] = await transcribe(stt, speech(0.6))
    assert frame.text == "Sí, claro."


async def test_ghost_at_the_end_of_a_turn_is_removed(make_stt) -> None:
    stt, _ = make_stt([("Me gusta mucho.", -0.1), ("Me gusta mucho. ¿Qué tal?", -0.3)])
    await transcribe(stt, speech(1.5))
    [frame] = await transcribe(stt, speech(0.3))
    # Le texte du tour est renvoyé tel quel pour que la fin de tour soit confirmée.
    assert frame.text == "Me gusta mucho."
    assert len(stt._turn.segments) == 1


# -- point 3 : amorce de Whisper -----------------------------------------------------------


async def test_whisper_gets_the_personal_prompt(make_stt) -> None:
    prompt = whisper_prompt("Cantin", "el trabajo")
    stt, fake = make_stt([("Soy desarrollador.", -0.1)], prompt=prompt)
    await transcribe(stt, speech(1.0))
    assert fake.calls[0][1] == prompt


async def test_whisper_output_copying_the_prompt_is_dropped(make_stt) -> None:
    stt, _ = make_stt([("Conversación en español con un estudiante, Cantin.", -0.3)])
    stt._prompt = whisper_prompt("Cantin")
    assert await transcribe(stt, np.zeros(RATE, np.int16).tobytes()) == []  # silence


async def test_unclear_short_answer_asks_profe_to_have_it_repeated(make_stt) -> None:
    # Mesure du 18/12 : « ¿Y tú? » → « Gracias. » (-0,77), jeté, et Profe restait muet.
    stt, _ = make_stt([("Gracias.", -0.77), ("¿Y tú? Bien.", -0.2)])
    [frame] = await transcribe(stt, speech(0.3))
    assert frame.text == UNCLEAR_MARKER
    assert stt._turn.segments == []
    # Si l'élève continue, sa vraie phrase remplace le marqueur.
    [frame] = await transcribe(stt, speech(1.0))
    assert frame.text == "¿Y tú? Bien."


async def test_turn_end_waits_for_the_whole_turn_transcription(make_stt) -> None:
    # Le délai de sécurité couvre la retranscription du tour entier (défaut Pipecat : 1 s).
    stt, _ = make_stt([])
    assert stt.service_metadata_frame().ttfs_p99_latency == 2.5


async def test_transcription_finished_after_the_turn_ended_is_dropped(make_stt) -> None:
    # Relecture : si Pipecat clôt le tour pendant que Whisper transcrit, le résultat
    # (ancien tour + segment) ne doit pas ouvrir le tour suivant.
    stt, fake = make_stt([("Me gusta mucho.", -0.1), ("Me gusta mucho la comida.", -0.1)])
    await transcribe(stt, speech(1.0))
    original = fake.transcribe

    def slow_transcribe(audio, **kwargs):
        stt._turn.reset()  # fin du tour pendant la transcription
        return original(audio, **kwargs)

    fake.transcribe = slow_transcribe
    assert await transcribe(stt, speech(1.0)) == []
    assert stt._turn.text == "" and stt._turn.segments == []


def test_whisper_is_never_downloaded(monkeypatch) -> None:
    # Relecture : WhisperModel("deepdml/…") téléchargeait 1,6 Go si le cache était vide.
    import faster_whisper

    calls: list[dict] = []

    def missing(name, **kwargs):
        calls.append(kwargs)
        raise FileNotFoundError("pas de cache")

    monkeypatch.setattr(faster_whisper, "WhisperModel", missing)
    monkeypatch.setattr(services, "_whisper_cache", {})
    voice = VoiceSettings(_env_file=None, whisper_model="org/absent", whisper_device="cpu")
    with pytest.raises(FileNotFoundError, match="Aucun téléchargement automatique"):
        services.load_whisper(voice)
    assert calls[0]["local_files_only"] is True


async def test_noise_while_profe_speaks_does_not_interrupt() -> None:
    # Relecture : un bruit pendant que Profe parle l'interrompait, puis le fantôme était
    # jeté et Profe se taisait. Pendant qu'il parle, seuls des mots transcrits coupent.
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        BotStoppedSpeakingFrame,
        VADUserStartedSpeakingFrame,
    )

    strategy = QuietBotVADStartStrategy()
    started: list[bool] = []

    async def report(**kwargs) -> None:
        started.append(True)

    strategy.report_user_turn_started = report
    await strategy.process_frame(BotStartedSpeakingFrame())
    await strategy.process_frame(VADUserStartedSpeakingFrame(start_secs=0.2))
    assert started == []
    await strategy.process_frame(BotStoppedSpeakingFrame())
    await strategy.process_frame(VADUserStartedSpeakingFrame(start_secs=0.2))
    assert started == [True]


def test_learner_turn_strategies_interrupt_on_words() -> None:
    from pipecat.turns.user_start import TranscriptionUserTurnStartStrategy

    turn_stop = LearnerTurnStopStrategy(turn_analyzer=MagicMock(), hesitation_secs=1.0)
    strategies = learner_turn_strategies(turn_stop)
    kinds = [type(s) for s in strategies.start]
    assert kinds == [QuietBotVADStartStrategy, TranscriptionUserTurnStartStrategy]
    assert strategies.stop == [turn_stop]


def test_idle_reprompts_are_limited_and_reset_when_the_student_speaks() -> None:
    reprompter = IdleReprompter(max_in_a_row=2)
    assert [reprompter.should_reprompt() for _ in range(3)] == [True, True, False]
    reprompter.turn_ended("Sí, me gusta.")
    assert reprompter.should_reprompt()


@pytest.mark.parametrize("text", ["", "  ", UNCLEAR_MARKER])
def test_noise_turn_does_not_reset_idle_reprompts(text: str) -> None:
    # Relecture : un bruit qui ouvre un tour puis est jeté (tour vide ou [INAUDIBLE]) ne
    # doit pas remettre le compte à zéro, sinon Profe relance plus de 2 fois de suite.
    reprompter = IdleReprompter(max_in_a_row=2)
    assert reprompter.should_reprompt() and reprompter.should_reprompt()
    reprompter.turn_ended(text)
    assert not reprompter.should_reprompt()


def test_idle_reprompt_defaults() -> None:
    voice = VoiceSettings(_env_file=None)
    assert 8.0 <= voice.idle_reprompt_secs <= 10.0
    assert voice.idle_reprompt_max >= 1


async def test_heard_audio_is_recorded_only_when_asked(make_stt, tmp_path) -> None:
    # 2e test humain : garder ce que Whisper a entendu pour analyser la reconnaissance.
    stt, _ = make_stt([("Hola.", -0.1)])
    await transcribe(stt, speech(1.0))
    assert not list(tmp_path.iterdir())

    stt, _ = make_stt([("Me gusta mucho.", -0.1)])
    stt._voice = stt._voice.model_copy(update={"record_dir": tmp_path})
    await transcribe(stt, speech(1.0))
    wavs = list(tmp_path.glob("*.wav"))
    assert len(wavs) == 1
    log = (tmp_path / "transcripts.tsv").read_text(encoding="utf-8")
    assert wavs[0].name in log and "Me gusta mucho." in log


def test_markers_copied_by_profe_are_removed_from_the_context() -> None:
    # Sinon le modèle revoit « [INAUDIBLE] Perdona… » dans l'historique et le recopie.
    context = LLMContext(
        messages=[
            {"role": "user", "content": "[INAUDIBLE]"},
            {"role": "assistant", "content": "[INAUDIBLE] Disculpa, ¿me lo repites?"},
        ]
    )
    strip_markers_from_last_reply(context)
    messages = context.get_messages()
    assert messages[-1]["content"] == "Disculpa, ¿me lo repites?"
    assert messages[0]["content"] == "[INAUDIBLE]"  # les avis du code restent côté élève
