"""Services Pipecat de Platícame : Whisper et Kokoro, avec modèles chargés une seule fois.

Pipecat crée un service par appel. Recharger Whisper (≈ 3 s) et Kokoro à chaque appel
serait lent et ferait varier la mémoire de la carte graphique : les modèles sont donc mis
en cache au niveau du processus (un seul utilisateur, un appel à la fois).
"""

import asyncio
import importlib.util
import os
import threading
from collections.abc import AsyncGenerator
from pathlib import Path

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.text.markdown_text_filter import MarkdownTextFilter
from pipecat.utils.time import time_now_iso8601

from app.voice.config import VoiceSettings
from app.voice.text import clean_transcript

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
    """Charge (une fois) le modèle faster-whisper décrit par les réglages."""
    from faster_whisper import WhisperModel

    key = (voice.whisper_model, voice.whisper_device, voice.whisper_compute_type)
    with _lock:
        if key not in _whisper_cache:
            if voice.whisper_device == "cuda":
                add_cuda_dll_dirs()
            logger.info(f"Chargement de Whisper {key}…")
            model = WhisperModel(
                voice.whisper_model,
                device=voice.whisper_device,
                compute_type=voice.whisper_compute_type,
            )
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


class PlaticameWhisperSTT(WhisperSTTService):
    """Whisper forcé en espagnol, modèle partagé entre les appels, recherche gloutonne.

    `beam_size=1` réduit la latence ; les hallucinations connues de Whisper (« Subtítulos
    realizados por… ») sont jetées avant d'atteindre le tuteur.
    """

    def __init__(self, *, voice: VoiceSettings, **kwargs):
        self._voice = voice
        super().__init__(
            settings=WhisperSTTService.Settings(
                model=voice.whisper_model,
                language=Language.ES,
                no_speech_prob=0.6,
                initial_prompt=voice.whisper_initial_prompt,
            ),
            device=voice.whisper_device,
            compute_type=voice.whisper_compute_type,
            **kwargs,
        )

    def _load(self):
        self._model = load_whisper(self._voice)

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        if not self._model:
            yield ErrorFrame("Modèle Whisper indisponible")
            return
        await self.start_processing_metrics()
        audio_float = np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0
        model = self._model
        voice = self._voice

        def transcribe() -> list:
            segments, _ = model.transcribe(
                audio_float,
                language="es",
                beam_size=voice.whisper_beam_size,
                initial_prompt=voice.whisper_initial_prompt,
                condition_on_previous_text=False,
                without_timestamps=True,
                vad_filter=False,
            )
            return list(segments)

        segments = await asyncio.to_thread(transcribe)
        await self.stop_processing_metrics()
        text = " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.6)
        text = clean_transcript(text)
        if text:
            logger.debug(f"Transcription : [{text}]")
            yield TranscriptionFrame(text, self._user_id, time_now_iso8601(), Language.ES)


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


def create_tts(voice: VoiceSettings, speed: float) -> TTSService:
    """Crée le service de synthèse vocale choisi dans les réglages."""
    # Filet de sécurité : retire l'éventuel markdown (astérisques…) avant la synthèse.
    filters = [MarkdownTextFilter()]
    if voice.tts_engine == "kokoro":
        return KokoroLatamTTS(voice=voice, speed=speed, text_filters=filters)
    from pipecat.services.piper.tts import PiperTTSService

    model_dir = voice.models_dir / "piper"
    if not (model_dir / f"{voice.piper_voice}.onnx").is_file():
        raise FileNotFoundError(f"Voix Piper absente : {model_dir / voice.piper_voice}.onnx")
    return PiperTTSService(
        settings=PiperTTSService.Settings(voice=voice.piper_voice),
        download_dir=model_dir,
        use_cuda=voice.tts_use_cuda,
        text_filters=filters,
    )
