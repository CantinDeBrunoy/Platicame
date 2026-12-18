"""Audio d'un tour de l'élève, transcrit d'un bloc (sans dépendance à Pipecat).

Le détecteur de voix coupe l'intervention d'un apprenant en plusieurs segments à chaque
pause. Transcrits un par un, ces segments perdent leur contexte : « Invontar », « misuna »,
« ¿Qué tal? » sur un souffle. On garde donc tous les segments du tour et on transcrit le
tour entier à chaque nouveau segment : Whisper complète toujours une fenêtre de 30 s, si
bien qu'un tour de 8 s ne coûte guère plus cher qu'un segment de 1 s.

Au-delà de `max_window_secs`, le texte déjà obtenu est figé (`committed_text`) et la
fenêtre repart du dernier segment ; le texte figé sert alors d'amorce à Whisper.
"""

from dataclasses import dataclass, field

import numpy as np

FRAME_SECS = 0.02
# Énergie minimale (int16) d'une trame de 20 ms pour la compter comme de la voix.
VOICE_FLOOR_RMS = 200.0
VOICE_RELATIVE_RMS = 0.15


def voiced_seconds(pcm: np.ndarray, sample_rate: int) -> float:
    """Durée (s) des trames de 20 ms assez énergiques pour contenir de la voix.

    Seuil relatif au maximum du segment (le gain du micro varie), avec un plancher.
    """
    frame = int(sample_rate * FRAME_SECS)
    count = len(pcm) // frame
    if count == 0:
        return 0.0
    frames = pcm[: count * frame].astype(np.float32).reshape(count, frame)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    threshold = max(VOICE_FLOOR_RMS, VOICE_RELATIVE_RMS * float(rms.max()))
    return float(np.count_nonzero(rms >= threshold)) * FRAME_SECS


@dataclass
class TurnAudio:
    """Segments de parole du tour en cours et texte déjà obtenu."""

    sample_rate: int = 16000
    max_window_secs: float = 28.0
    segments: list[np.ndarray] = field(default_factory=list)
    committed_text: str = ""
    window_text: str = ""  # transcription de la fenêtre courante (segments gardés)
    # Numéro du tour, incrémenté à chaque `reset()` : une transcription lancée avant la fin
    # du tour et terminée après ne doit pas déborder sur le tour suivant.
    generation: int = 0

    @property
    def window_secs(self) -> float:
        return sum(len(s) for s in self.segments) / self.sample_rate

    @property
    def text(self) -> str:
        """Transcription du tour entier jusqu'ici."""
        return f"{self.committed_text} {self.window_text}".strip()

    def add(self, pcm: np.ndarray) -> float:
        """Ajoute un segment (int16) ; renvoie sa durée de voix en secondes."""
        if self.segments and self.window_secs + len(pcm) / self.sample_rate > self.max_window_secs:
            self.committed_text = self.text
            self.window_text = ""
            self.segments = []
        self.segments.append(pcm)
        return voiced_seconds(pcm, self.sample_rate)

    def drop_last(self) -> None:
        """Oublie le dernier segment (fantôme)."""
        if self.segments:
            self.segments.pop()

    @property
    def is_single_segment(self) -> bool:
        """Vrai si le tour ne contient pour l'instant qu'un segment, sans texte figé."""
        return len(self.segments) == 1 and not self.committed_text

    def window_audio(self) -> np.ndarray:
        """Audio de la fenêtre courante, en float32 entre -1 et 1 (format de Whisper)."""
        if not self.segments:
            return np.zeros(0, np.float32)
        return np.concatenate(self.segments).astype(np.float32) / 32768.0

    def reset(self) -> None:
        """Le tour est fini : on repart de zéro."""
        self.segments = []
        self.committed_text = ""
        self.window_text = ""
        self.generation += 1
