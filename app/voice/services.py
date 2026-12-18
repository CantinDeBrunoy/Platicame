"""Services Pipecat de Platícame : Whisper et Kokoro, avec modèles chargés une seule fois.

Pipecat crée un service par appel. Recharger Whisper (≈ 3 s) et Kokoro à chaque appel
serait lent et ferait varier la mémoire de la carte graphique : les modèles sont donc mis
en cache au niveau du processus (un seul utilisateur, un appel à la fois).
"""

import asyncio
import importlib.util
import os
import threading
import time
import wave
from collections.abc import AsyncGenerator
from pathlib import Path

import numpy as np
from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    ErrorFrame,
    Frame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.text.transforms.strip_markdown import strip_markdown
from pipecat.utils.time import time_now_iso8601

from app.voice.config import VoiceSettings
from app.voice.text import (
    UNCLEAR_MARKER,
    clean_transcript,
    is_ghost,
    spoken_text,
    strip_ghost_suffix,
    whisper_prompt,
)
from app.voice.turn_audio import TurnAudio

_lock = threading.Lock()
_whisper_cache: dict[tuple[str, str, str], object] = {}
_kokoro_cache: dict[tuple[str, str], object] = {}

KOKORO_MODEL_FILE = "kokoro-v1.0.onnx"
KOKORO_VOICES_FILE = "voices-v1.0.bin"


def add_cuda_dll_dirs() -> None:
    """Sous Windows, rend visibles les DLL CUDA installées par pip (cuBLAS pour Whisper)."""
    if os.name != "nt" or importlib.util.find_spec("nvidia") is None:
        return
    import nvidia  # paquet d'espace de noms installé par nvidia-cublas-cu12

    for root in nvidia.__path__:
        for bin_dir in Path(root).glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            if str(bin_dir) not in os.environ.get("PATH", ""):
                os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"


def load_whisper(voice: VoiceSettings):
    """Charge (une fois) le modèle faster-whisper décrit par les réglages.

    Ne télécharge rien : le modèle doit déjà être dans le cache Hugging Face (ou
    `whisper_model` doit être un dossier local), sinon une erreur claire est levée.
    """
    from faster_whisper import WhisperModel

    key = (voice.whisper_model, voice.whisper_device, voice.whisper_compute_type)
    with _lock:
        if key not in _whisper_cache:
            if voice.whisper_device == "cuda":
                add_cuda_dll_dirs()
            logger.info(f"Chargement de Whisper {key}…")
            try:
                model = WhisperModel(
                    voice.whisper_model,
                    device=voice.whisper_device,
                    compute_type=voice.whisper_compute_type,
                    local_files_only=True,
                )
            except FileNotFoundError as exc:  # LocalEntryNotFoundError en hérite
                raise FileNotFoundError(
                    f"Modèle Whisper « {voice.whisper_model} » absent du cache local. "
                    "Aucun téléchargement automatique : téléchargez-le une fois (avec "
                    "l'accord de l'utilisateur, ≈ 1,6 Go pour large-v3-turbo) ou indiquez "
                    "un dossier local dans PLATICAME_VOICE_WHISPER_MODEL."
                ) from exc
            # Préchauffage : la première transcription sur GPU prend ≈ 3 s, les suivantes 0,3 s.
            segments, _ = model.transcribe(np.zeros(16000, dtype=np.float32), language="es")
            list(segments)
            _whisper_cache[key] = model
        return _whisper_cache[key]


def kokoro_paths(voice: VoiceSettings) -> tuple[Path, Path]:
    """Chemins attendus des fichiers de Kokoro (modèle ONNX et voix)."""
    base = voice.models_dir / "kokoro"
    return base / KOKORO_MODEL_FILE, base / KOKORO_VOICES_FILE


def load_kokoro(voice: VoiceSettings):
    """Charge (une fois) Kokoro. Ne télécharge rien : les fichiers doivent être présents."""
    from kokoro_onnx import Kokoro

    model_path, voices_path = kokoro_paths(voice)
    key = (str(model_path), str(voices_path))
    with _lock:
        if key not in _kokoro_cache:
            missing = [p for p in (model_path, voices_path) if not p.is_file()]
            if missing:
                raise FileNotFoundError(
                    "Fichiers de Kokoro absents : " + ", ".join(map(str, missing))
                )
            logger.info(f"Chargement de Kokoro depuis {model_path.parent}…")
            import onnxruntime as ort

            # Threads limités et sans attente active : sinon onnxruntime occupe tous les
            # cœurs entre deux phrases et ralentit Whisper et la boucle temps réel.
            options = ort.SessionOptions()
            options.intra_op_num_threads = voice.kokoro_threads
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            options.add_session_config_entry("session.inter_op.allow_spinning", "0")
            session = ort.InferenceSession(
                str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
            )
            _kokoro_cache[key] = Kokoro.from_session(session, str(voices_path))
        return _kokoro_cache[key]


class TurnTranscriptionFrame(TranscriptionFrame):
    """Transcription du tour entier de l'élève jusqu'ici : remplace les précédentes du tour."""


class PlaticameWhisperSTT(WhisperSTTService):
    """Whisper forcé en espagnol, qui transcrit le tour entier de l'élève d'un bloc.

    À chaque fin de segment (pause détectée par le VAD), le segment rejoint ceux du tour en
    cours et tout le tour est retranscrit (voir `TurnAudio`) ; la trame émise
    (`TurnTranscriptionFrame`) remplace donc la transcription précédente du même tour.
    Le tour repart de zéro quand Pipecat déclare la fin du tour (`UserStoppedSpeakingFrame`).

    Segments fantômes : un tour réduit à un segment court où Whisper doute est jeté ; un
    segment très court qui n'ajoute qu'une formule fantôme en fin de tour est retiré.
    Si Profe se taisait (il attendait l'élève) et que le segment contenait vraiment de la
    voix, le tour devient `UNCLEAR_MARKER` : Profe demandera de répéter, au lieu de rester
    muet sur un « ¿Y tú? » mal reconnu.
    `beam_size=1` réduit la latence.
    """

    def __init__(self, *, voice: VoiceSettings, prompt: str | None = None, **kwargs):
        self._voice = voice
        self._prompt = prompt or whisper_prompt()
        self._turn = TurnAudio()
        self._bot_speaking = False
        self._recorded = 0
        super().__init__(
            settings=WhisperSTTService.Settings(
                model=voice.whisper_model,
                language=Language.ES,
                no_speech_prob=0.6,
                initial_prompt=self._prompt,
            ),
            device=voice.whisper_device,
            compute_type=voice.whisper_compute_type,
            ttfs_p99_latency=voice.stt_ttfs_p99_secs,
            **kwargs,
        )

    def _load(self):
        self._model = load_whisper(self._voice)

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, UserStoppedSpeakingFrame):
            self._turn.reset()
        elif isinstance(frame, BotStartedSpeakingFrame):
            self._bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self._bot_speaking = False

    def _transcribe(self, audio: np.ndarray, prompt: str) -> tuple[str, float]:
        """Transcrit (dans un thread) ; renvoie le texte et la log-probabilité moyenne."""
        segments, _ = self._model.transcribe(
            audio,
            language="es",
            beam_size=self._voice.whisper_beam_size,
            initial_prompt=prompt,
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=False,
        )
        kept = [s for s in segments if s.no_speech_prob < 0.6]
        if not kept:
            return "", 0.0
        text = " ".join(s.text.strip() for s in kept)
        return text, float(np.mean([s.avg_logprob for s in kept]))

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        if not self._model:
            yield ErrorFrame("Modèle Whisper indisponible")
            return
        turn, voice = self._turn, self._voice
        generation = turn.generation
        voiced = turn.add(np.frombuffer(audio, dtype=np.int16))
        previous_window = turn.window_text  # vide si la fenêtre vient d'être figée
        prompt = self._prompt
        if turn.committed_text:
            prompt = f"{prompt} {turn.committed_text[-200:]}"

        await self.start_processing_metrics()
        window = turn.window_audio()
        text, logprob = await asyncio.to_thread(self._transcribe, window, prompt)
        await self.stop_processing_metrics()
        self._record(window, generation, text, logprob, voiced)
        if turn.generation != generation:
            # Pipecat a clos le tour pendant la transcription (Whisper plus lent que le
            # délai de sécurité) : ce texte mêle l'ancien tour et ne doit pas ouvrir le
            # suivant (texte en double, réponse de trop).
            logger.warning(f"Transcription arrivée après la fin du tour, jetée : [{text}]")
            return
        text = clean_transcript(text)

        if turn.is_single_segment and is_ghost(
            text,
            logprob,
            voiced,
            prompt,
            short_secs=voice.ghost_short_secs,
            max_logprob=voice.ghost_max_logprob,
            phrase_max_logprob=voice.ghost_phrase_max_logprob,
        ):
            logger.debug(
                f"Segment fantôme jeté : [{text}] (log-prob {logprob:.2f}, voix {voiced:.2f} s)"
            )
            turn.drop_last()
            if not self._bot_speaking and voiced >= voice.unclear_min_secs:
                yield TurnTranscriptionFrame(
                    UNCLEAR_MARKER, self._user_id, time_now_iso8601(), Language.ES
                )
            return
        kept = strip_ghost_suffix(previous_window, text, voiced) if text else previous_window
        if kept != text:
            logger.debug(f"Fin fantôme retirée : [{text}] → [{kept}] (voix {voiced:.2f} s)")
            turn.drop_last()
        turn.window_text = kept
        if turn.text:
            logger.debug(f"Transcription du tour : [{turn.text}] (log-prob {logprob:.2f})")
            yield TurnTranscriptionFrame(turn.text, self._user_id, time_now_iso8601(), Language.ES)

    def _record(
        self, window: np.ndarray, generation: int, text: str, logprob: float, voiced: float
    ) -> None:
        """Garde la fenêtre entendue par Whisper et sa transcription (si `record_dir`)."""
        folder = self._voice.record_dir
        if not folder:
            return
        try:
            folder.mkdir(parents=True, exist_ok=True)
            self._recorded += 1
            name = f"tour{generation:03d}_{self._recorded:04d}.wav"
            pcm = (np.clip(window, -1.0, 1.0) * 32767).astype(np.int16)
            with wave.open(str(folder / name), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(self._turn.sample_rate)
                wav.writeframes(pcm.tobytes())
            line = f"{time.strftime('%H:%M:%S')}\t{name}\t{logprob:.2f}\t{voiced:.2f}\t{text}\n"
            with open(folder / "transcripts.tsv", "a", encoding="utf-8") as log:
                log.write(line)
        except OSError:
            logger.exception("Enregistrement de la fenêtre Whisper impossible")


class KokoroLatamTTS(TTSService):
    """Kokoro (kokoro-onnx, processeur) en espagnol d'Amérique latine, phrase par phrase.

    Le service de base de Pipecat découpe le flux du LLM en phrases : chaque phrase est
    synthétisée dès qu'elle est complète, pendant que le LLM écrit la suivante.
    """

    def __init__(self, *, voice: VoiceSettings, speed: float = 1.0, **kwargs):
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            settings=TTSSettings(model=None, voice=voice.kokoro_voice, language=Language.ES),
            **kwargs,
        )
        self._kokoro = load_kokoro(voice)
        self._voice_id = voice.kokoro_voice
        self._lang = voice.kokoro_lang
        self._speed = speed
        if self._voice_id not in self._kokoro.voices:
            raise ValueError(f"Voix Kokoro inconnue : {self._voice_id}")

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        try:
            await self.start_tts_usage_metrics(text)
            stream = self._kokoro.create_stream(
                text, voice=self._voice_id, lang=self._lang, speed=self._speed
            )
            async for samples, sample_rate in stream:
                await self.stop_ttfb_metrics()
                yield TTSAudioRawFrame(
                    audio=(samples * 32767).astype(np.int16).tobytes(),
                    sample_rate=sample_rate,
                    num_channels=1,
                    context_id=context_id,
                )
        except Exception as exc:  # une phrase ratée ne doit pas couper l'appel
            logger.exception("Kokoro a échoué")
            yield ErrorFrame(error=f"Kokoro : {exc}")
        finally:
            await self.stop_ttfb_metrics()


async def _spoken_text_transform(text: str, text_type) -> str:
    """Transformation Pipecat : retire rires écrits (« jaja »), émojis et markdown."""
    return spoken_text(text)


def create_tts(voice: VoiceSettings, speed: float) -> TTSService:
    """Crée le service de synthèse vocale choisi dans les réglages."""
    # Filet de sécurité derrière le prompt : ce qui s'écrit mais ne se dit pas est retiré
    # avant la synthèse (le test humain a entendu « jaja » lu à voix haute).
    transforms = [("*", strip_markdown), ("*", _spoken_text_transform)]
    if voice.tts_engine == "kokoro":
        return KokoroLatamTTS(voice=voice, speed=speed, text_transforms=transforms)
    try:
        from pipecat.services.piper.tts import PiperTTSService
    except ImportError:
        logger.warning(
            "Moteur Piper non installé (optionnel, licence GPL-3.0) : voix Kokoro à la "
            "place. Pour Piper : pip install -e .[voice,voice-piper]"
        )
        return KokoroLatamTTS(voice=voice, speed=speed, text_transforms=transforms)

    model_dir = voice.models_dir / "piper"
    if not (model_dir / f"{voice.piper_voice}.onnx").is_file():
        raise FileNotFoundError(f"Voix Piper absente : {model_dir / voice.piper_voice}.onnx")
    return PiperTTSService(
        # Vitesse par niveau : Piper allonge les phonèmes (length_scale = 1 / vitesse).
        settings=PiperTTSService.Settings(
            voice=voice.piper_voice, length_scale=round(1 / speed, 3)
        ),
        download_dir=model_dir,
        use_cuda=voice.tts_use_cuda,
        text_transforms=transforms,
    )
