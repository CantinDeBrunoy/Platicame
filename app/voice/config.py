"""Configuration de la chaîne vocale : modèles, réglages de la détection de fin de tour.

Ce module ne dépend pas de Pipecat : il se teste sans carte graphique.

La « patience » est le temps que Profe laisse à l'élève avant de considérer qu'il a fini
de parler. Elle dépend du niveau : un débutant cherche ses mots, un C1 enchaîne.
Trois réglages la composent (voir TurnPatience) :
- `vad_stop_secs` : silence minimal avant de consulter le modèle Smart Turn ;
- `max_silence_secs` : silence au bout duquel le tour est clos même si Smart Turn juge la
  phrase inachevée (la « patience » au sens du brief : environ 1,5 s en A2, 0,6 s en C1) ;
- `hesitation_secs` : silence accordé quand la transcription montre que l'élève cherche
  ses mots (« Me gusta mucho... », « Y... », phrase finie par « pero ») : le test humain a
  montré qu'un apprenant se tait souvent plus longtemps que `max_silence_secs` au milieu
  d'une idée.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config import Settings, get_settings
from app.shared.types import CefrLevel

TtsEngine = Literal["kokoro", "piper"]

# Modèle Whisper par défaut : large-v3-turbo converti pour CTranslate2 (≈ 1,6 Go).
WHISPER_LARGE_V3_TURBO = "deepdml/faster-whisper-large-v3-turbo-ct2"

_LEVEL_RE = re.compile(r"^(A1|A2|B1|B2|C1|C2)(?:\.(1|2))?$")


class VoiceSettings(BaseSettings):
    """Réglages de la voix. Chaque champ peut être surchargé par PLATICAME_VOICE_<NOM>."""

    model_config = SettingsConfigDict(
        env_prefix="PLATICAME_VOICE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Dossier des modèles téléchargés (Kokoro, Piper). Hors du dépôt.
    models_dir: Path = Path.home() / ".cache" / "platicame"

    # Parole → texte (faster-whisper)
    whisper_model: str = WHISPER_LARGE_V3_TURBO
    whisper_device: Literal["cuda", "cpu"] = "cuda"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = Field(default=1, ge=1)
    # Segments fantômes (bruit, souffle, « euh » transcrits en « ¡Gracias! ») : un tour d'un
    # seul segment court (moins de `ghost_short_secs` de voix) est jeté si Whisper doute
    # (log-probabilité moyenne sous `ghost_max_logprob`), ou s'il donne une formule typique
    # des fantômes avec une log-probabilité sous `ghost_phrase_max_logprob`. Valeurs tirées
    # de mesures : fantômes entre -0,5 et -1,1 ; vraies phrases courtes vers -0,1 / -0,2.
    ghost_short_secs: float = 1.0
    ghost_max_logprob: float = -0.5
    ghost_phrase_max_logprob: float = -0.3
    # Durée de voix au-delà de laquelle un segment jeté, quand Profe attendait, devient
    # « [INAUDIBLE] » (Profe demande de répéter) au lieu d'être ignoré.
    unclear_min_secs: float = 0.15
    # Délai de sécurité de Pipecat entre la fin de la parole et la transcription finale :
    # passé ce délai, le tour se ferme avec le texte déjà reçu. La valeur par défaut (1 s)
    # était trop courte pour la retranscription du tour entier (0,4–1 s + attente du VAD) :
    # le tour se fermait sur l'ancien texte et la transcription complète en ouvrait un
    # second (texte en double, mesure du 18/12). Le cas normal reste immédiat : le tour se
    # ferme dès que la transcription arrive.
    stt_ttfs_p99_secs: float = 2.5
    # Relance douce quand l'élève se tait après une réplique de Profe (0 = jamais),
    # au plus `idle_reprompt_max` fois de suite ; ensuite Profe attend en silence.
    idle_reprompt_secs: float = 9.0
    idle_reprompt_max: int = 2
    # Dossier où garder ce que Whisper entend (un WAV par fenêtre transcrite + journal
    # `transcripts.tsv`), pour analyser la reconnaissance après un test humain. Vide =
    # rien n'est enregistré (par défaut : la voix de l'élève ne quitte pas la mémoire).
    record_dir: Path | None = None

    # Texte → parole. Piper es_MX-claude-high : voix choisie par l'utilisateur après
    # écoute (18/12) ; es_MX-ald-medium lui plaît aussi. Si Piper n'est pas installé
    # (extra `voice-piper`, GPL-3.0), l'appel passe sur Kokoro avec un avertissement.
    tts_engine: TtsEngine = "piper"
    kokoro_voice: str = "em_alex"
    # Code espeak-ng : « es-419 » = espagnol d'Amérique latine (seseo, pas de « θ »).
    kokoro_lang: str = "es-419"
    kokoro_threads: int = Field(default=4, ge=1)
    piper_voice: str = "es_MX-claude-high"
    tts_use_cuda: bool = False

    # LLM du tuteur : None = Settings.model_tutor.
    tutor_model: str | None = None
    tutor_temperature: float = 0.7
    tutor_max_tokens: int = Field(default=160, ge=16)
    ollama_keep_alive: str = "30m"

    # Détection de la voix (Silero)
    vad_confidence: float = 0.7
    vad_start_secs: float = 0.2
    vad_min_volume: float = 0.6

    # Multiplie toutes les patiences (1.0 = table par défaut, 1.3 = 30 % plus patient).
    patience_scale: float = Field(default=1.0, gt=0)

    # Serveur de test (scripts/run_voice.py)
    host: str = "127.0.0.1"
    port: int = 7860


@lru_cache
def get_voice_settings() -> VoiceSettings:
    """Renvoie les réglages de la voix (instance unique, mise en cache)."""
    return VoiceSettings()


@dataclass(frozen=True)
class TurnPatience:
    """Patience de Profe à la fin d'une phrase de l'élève (en secondes)."""

    vad_stop_secs: float
    max_silence_secs: float
    hesitation_secs: float


# Table par niveau CECR : (silence avant consultation de Smart Turn, silence maximal,
# silence accordé à une phrase visiblement inachevée).
_PATIENCE_TABLE: dict[CefrLevel, tuple[float, float, float]] = {
    "A1": (0.45, 1.8, 3.0),
    "A2": (0.35, 1.5, 2.6),
    "B1": (0.25, 1.2, 2.2),
    "B2": (0.2, 0.9, 1.8),
    "C1": (0.2, 0.6, 1.3),
    "C2": (0.2, 0.5, 1.1),
}

# Vitesse de la voix par niveau (1.0 = normale).
_SPEED_TABLE: dict[CefrLevel, float] = {
    "A1": 0.85,
    "A2": 0.9,
    "B1": 0.95,
    "B2": 1.0,
    "C1": 1.0,
    "C2": 1.0,
}


def parse_level(level: str) -> CefrLevel:
    """Extrait le niveau CECR (« B1 ») d'un niveau ou d'un sous-niveau (« B1.2 »)."""
    match = _LEVEL_RE.match(level.strip().upper())
    if not match:
        raise ValueError(f"Niveau CECR invalide : {level!r}")
    return match.group(1)  # type: ignore[return-value]


def patience_for_level(level: str, scale: float = 1.0) -> TurnPatience:
    """Renvoie la patience adaptée au niveau (« A2 », « B1.1 »…), multipliée par `scale`."""
    if scale <= 0:
        raise ValueError("Le facteur de patience doit être positif.")
    vad_stop, max_silence, hesitation = (x * scale for x in _PATIENCE_TABLE[parse_level(level)])
    max_silence = max(max_silence, vad_stop)
    return TurnPatience(
        vad_stop_secs=round(vad_stop, 3),
        max_silence_secs=round(max_silence, 3),
        hesitation_secs=round(max(hesitation, max_silence), 3),
    )


def speech_speed_for_level(level: str) -> float:
    """Vitesse de la voix de Profe selon le niveau (plus lente pour les débutants)."""
    return _SPEED_TABLE[parse_level(level)]


@dataclass(frozen=True)
class CallConfig:
    """Tout ce qu'il faut pour monter un appel, calculé sans toucher au GPU."""

    level: str
    system_prompt: str
    patience: TurnPatience
    tts_speed: float
    tutor_model: str
    ollama_base_url: str
    voice: VoiceSettings
    student_name: str = ""
    topic: str | None = None


def build_call_config(
    level: str,
    system_prompt: str,
    *,
    voice: VoiceSettings | None = None,
    settings: Settings | None = None,
    student_name: str = "",
    topic: str | None = None,
) -> CallConfig:
    """Assemble la configuration d'un appel à partir du niveau et du prompt du tuteur.

    `student_name` et `topic` (thème de l'appel, s'il est connu) servent d'amorce à Whisper.
    """
    voice = voice or get_voice_settings()
    settings = settings or get_settings()
    return CallConfig(
        level=level,
        system_prompt=system_prompt,
        patience=patience_for_level(level, voice.patience_scale),
        tts_speed=speech_speed_for_level(level),
        tutor_model=voice.tutor_model or settings.model_tutor,
        ollama_base_url=settings.ollama_url.rstrip("/"),
        voice=voice,
        student_name=student_name,
        topic=topic,
    )
