"""Conversion de ce qui se passe pendant l'appel en LiveEvent (types gelés de app/shared/types).

Ce module ne dépend pas de Pipecat. `CallEventTracker` est une machine à états pure : on lui
signale les faits (l'élève parle, se tait, Whisper a transcrit, Profe parle…), avec l'heure,
et elle renvoie les LiveEvent à envoyer à l'interface. L'adaptateur Pipecat
(app/voice/pipeline.py) traduit les trames Pipecat en appels à ce tracker.

Numérotation des tours (`turn_index`) : c'est la position de la ligne dans la transcription
de l'appel (0, 1, 2… tous interlocuteurs confondus), comme l'index de
`SessionReport.transcript`. `ErrorItem.turn_index` désigne donc la ligne de l'élève fautive.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.shared.types import (
    LatencyEvent,
    LiveEvent,
    LiveEventAdapter,
    Speaker,
    StateEvent,
    TeacherState,
    TranscriptEvent,
)

# Délai après la fin de la voix (VAD) avant d'afficher « waiting_patiently » si le tour
# n'est pas encore clos : évite un clignotement quand Smart Turn conclut vite.
WAITING_DISPLAY_DELAY_S = 0.35


def to_wire(event: LiveEvent) -> dict[str, Any]:
    """Sérialise un LiveEvent en dict JSON (clés camelCase du contrat d'API)."""
    return LiveEventAdapter.dump_python(event, mode="json")


@dataclass(frozen=True)
class UserUtterance:
    """Une intervention complète de l'élève, transmise au correcteur (point d'accroche T03).

    Parameters:
        text: transcription finale de l'intervention.
        turn_index: position de la ligne dans la transcription de l'appel.
        context: les dernières lignes de l'appel avant celle-ci, au format « Profe: … » /
            « Alumno: … », pour remplir `{{contexto}}` du correcteur.
    """

    text: str
    turn_index: int
    context: str


# Signature du point d'accroche du correcteur : appelé (sans bloquer l'appel) à chaque
# intervention finale de l'élève. Il publie ses CorrectionEvent via `CallSession.events`.
UtteranceHook = Callable[[UserUtterance], Awaitable[None]]

_SPEAKER_LABEL: dict[Speaker, str] = {"user": "Alumno", "teacher": "Profe"}


class CallEventTracker:
    """Machine à états des événements temps réel d'un appel.

    Chaque méthode reçoit l'heure (`now`, en secondes, horloge monotone ou murale tant
    qu'elle est cohérente) et renvoie la liste des LiveEvent à émettre.
    """

    def __init__(self, context_lines: int = 4) -> None:
        self.state: TeacherState | None = None
        self.lines: list[tuple[Speaker, str]] = []  # transcription finale de l'appel
        self._context_lines = context_lines
        self._user_text = ""  # transcription en cours du tour de l'élève
        self._teacher_text = ""  # texte prononcé du tour de Profe en cours
        self._user_speaking = False
        self._vad_stopped_at: float | None = None  # pour « waiting_patiently »
        self._speech_end_at: float | None = None  # fin réelle de la parole de l'élève
        self._awaiting_reply = False  # tour de l'élève clos, Profe n'a pas encore parlé
        self.latencies_ms: list[float] = []

    # -- utilitaires -------------------------------------------------------------------

    @property
    def next_turn_index(self) -> int:
        return len(self.lines)

    def _set_state(self, value: TeacherState) -> list[LiveEvent]:
        if self.state == value:
            return []
        self.state = value
        return [StateEvent(value=value)]

    def context_before(self, index: int) -> str:
        """Les dernières lignes avant `index`, une par ligne, préfixées par l'interlocuteur."""
        start = max(0, index - self._context_lines)
        return "\n".join(f"{_SPEAKER_LABEL[s]}: {t}" for s, t in self.lines[start:index])

    def _append_line(self, speaker: Speaker, text: str) -> TranscriptEvent:
        index = self.next_turn_index
        self.lines.append((speaker, text))
        return TranscriptEvent(speaker=speaker, text=text, final=True, turn_index=index)

    # -- l'élève -----------------------------------------------------------------------

    def call_started(self) -> list[LiveEvent]:
        """Début de l'appel : Profe écoute (il va saluer juste après)."""
        return self._set_state("listening")

    def user_started_speaking(self, now: float) -> list[LiveEvent]:
        """La voix de l'élève est détectée (y compris quand il coupe la parole à Profe)."""
        self._user_speaking = True
        self._vad_stopped_at = None
        self._speech_end_at = None  # la fin de parole sera celle de la prochaine pause
        return self._set_state("listening")

    def user_paused(self, now: float, stop_secs: float) -> list[LiveEvent]:
        """La VAD signale un silence ; la parole s'est réellement arrêtée `stop_secs` plus tôt."""
        self._user_speaking = False
        self._vad_stopped_at = now
        self._speech_end_at = now - stop_secs
        return []

    def tick(self, now: float) -> list[LiveEvent]:
        """À appeler régulièrement : passe à « waiting_patiently » si l'élève fait une pause
        sans que son tour soit clos."""
        if (
            self._vad_stopped_at is not None
            and not self._user_speaking
            and now - self._vad_stopped_at >= WAITING_DISPLAY_DELAY_S
            and self.state == "listening"
        ):
            return self._set_state("waiting_patiently")
        return []

    def user_transcript(self, text: str, *, replace: bool = False) -> list[LiveEvent]:
        """Transcription provisoire de l'élève : sous-titre affiché pendant le tour.

        `replace=True` : `text` couvre tout le tour (Whisper retranscrit le tour entier) et
        remplace le sous-titre ; sinon c'est un morceau ajouté à la suite.
        """
        text = text.strip()
        if not text:
            return []
        self._user_text = text if replace else f"{self._user_text} {text}".strip()
        return [
            TranscriptEvent(
                speaker="user", text=self._user_text, final=False, turn_index=self.next_turn_index
            )
        ]

    def user_turn_ended(
        self, now: float, text: str | None = None
    ) -> tuple[list[LiveEvent], UserUtterance | None]:
        """Le tour de l'élève est clos (Smart Turn ou patience épuisée) : Profe réfléchit.

        `text` est la transcription agrégée par Pipecat ; à défaut, celle accumulée ici.
        Renvoie aussi l'intervention à transmettre au correcteur, s'il y a du texte.
        """
        self._vad_stopped_at = None
        self._user_speaking = False
        if self._speech_end_at is None:
            self._speech_end_at = now
        self._awaiting_reply = True
        events = self._set_state("thinking")
        final_text = (text or self._user_text).strip()
        self._user_text = ""
        if not final_text:
            return events, None
        index = self.next_turn_index
        context = self.context_before(index)
        events.append(self._append_line("user", final_text))
        return events, UserUtterance(text=final_text, turn_index=index, context=context)

    # -- Profe -------------------------------------------------------------------------

    def bot_started_speaking(self, now: float) -> list[LiveEvent]:
        """Premier son de Profe : mesure la latence depuis la fin de la parole de l'élève."""
        events = self._set_state("speaking")
        if self._awaiting_reply and self._speech_end_at is not None:
            ms = max(0.0, (now - self._speech_end_at) * 1000)
            self.latencies_ms.append(ms)
            events.append(LatencyEvent(ms=round(ms, 1)))
        self._awaiting_reply = False
        self._speech_end_at = None
        return events

    def bot_text(self, text: str) -> list[LiveEvent]:
        """Texte que Profe est en train de prononcer : sous-titre provisoire."""
        if not text.strip():
            return []
        joined = f"{self._teacher_text} {text.strip()}" if self._teacher_text else text.strip()
        self._teacher_text = joined
        return [
            TranscriptEvent(
                speaker="teacher", text=joined, final=False, turn_index=self.next_turn_index
            )
        ]

    def bot_turn_ended(self, text: str | None = None) -> list[LiveEvent]:
        """Fin du tour de Profe (terminé ou interrompu) : ligne finale de la transcription."""
        final_text = (text or self._teacher_text).strip()
        self._teacher_text = ""
        if not final_text:
            return []
        return [self._append_line("teacher", final_text)]

    def bot_stopped_speaking(self, now: float) -> list[LiveEvent]:
        """Profe a fini de parler : il écoute (sauf si l'élève a déjà repris la parole)."""
        return self._set_state("listening")
