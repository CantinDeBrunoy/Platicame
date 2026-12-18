"""État de l'élève dans le programme : historique des appels notés et avancement par unité.

Tout est immuable : les fonctions de `planner.py` renvoient un nouvel état. La base de
données (voir `store.py`) ne fait que ranger et relire ces objets.

La carte « unité » est une carte FSRS (bibliothèque `fsrs`, comme app/srs), sans étapes
d'apprentissage de quelques minutes : une unité validée revient au plus tôt le lendemain.
"""

from datetime import datetime
from typing import Literal

import fsrs
from pydantic import BaseModel, ConfigDict, Field

from app.shared.types import CefrLevel, Grade20
from app.srs import SrsCard
from app.srs.cards import UtcDatetime, to_utc

# `free` : conversation libre, dernier recours quand le programme n'a rien à proposer.
CallKind = Literal["lesson", "roleplay", "mission", "unit_review", "free"]

# Planificateur des cartes « unité » : pas d'étapes en minutes (une unité ne se révise pas
# dix minutes après sa mission) et pas d'aléa (plans déterministes).
UNIT_SCHEDULER = fsrs.Scheduler(learning_steps=(), relearning_steps=(), enable_fuzzing=False)

_STATE_NAMES: dict[fsrs.State, str] = {
    fsrs.State.Learning: "learning",
    fsrs.State.Review: "review",
    fsrs.State.Relearning: "relearning",
}
_STATES: dict[str, fsrs.State] = {v: k for k, v in _STATE_NAMES.items()}


class StateModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CallRecord(StateModel):
    """Un appel du programme, déjà noté."""

    at: UtcDatetime
    kind: CallKind
    unit_id: str  # vide pour une conversation libre
    roleplay_id: str | None = None  # jeu de rôle, scène ou mission joué
    grade20: Grade20
    mission_done: bool | None = None  # `mision_cumplida` de l'évaluateur, s'il y en a
    chosen: bool = False  # choisi par l'élève plutôt que proposé
    session_id: str | None = None


class UnitCard(StateModel):
    """État FSRS de la révision d'une unité validée."""

    state: Literal["learning", "review", "relearning"] = "review"
    step: int | None = None
    stability: float | None = None
    difficulty: float | None = None
    due: UtcDatetime
    last_review: UtcDatetime | None = None
    reps: int = Field(default=0, ge=0)

    def rate(self, rating: fsrs.Rating, now: datetime) -> "UnitCard":
        """Révision notée `rating` à l'instant `now` (jamais avant la dernière révision)."""
        now = to_utc(now)
        if self.last_review is not None and now < self.last_review:
            now = self.last_review
        card = fsrs.Card(
            card_id=0,
            state=_STATES[self.state],
            step=self.step,
            stability=self.stability,
            difficulty=self.difficulty,
            due=self.due,
            last_review=self.last_review,
        )
        card, _ = UNIT_SCHEDULER.review_card(card, rating, now)
        return UnitCard(
            state=_STATE_NAMES[card.state],  # type: ignore[arg-type]
            step=card.step,
            stability=card.stability,
            difficulty=card.difficulty,
            due=card.due,
            last_review=card.last_review,
            reps=self.reps + 1,
        )

    @classmethod
    def first(cls, rating: fsrs.Rating, now: datetime) -> "UnitCard":
        """Première carte d'une unité qui vient d'être validée."""
        now = to_utc(now)
        card, _ = UNIT_SCHEDULER.review_card(fsrs.Card(card_id=0, due=now), rating, now)
        return UnitCard(
            state=_STATE_NAMES[card.state],  # type: ignore[arg-type]
            step=card.step,
            stability=card.stability,
            difficulty=card.difficulty,
            due=card.due,
            last_review=card.last_review,
            reps=1,
        )


class UnitProgress(StateModel):
    """Avancement d'une unité. Une unité sans ligne n'a jamais été validée."""

    unit_id: str
    acquired: bool = False  # acquise par l'examen de départ (sans révision programmée)
    validated_at: UtcDatetime | None = None
    card: UnitCard | None = None

    @property
    def validated(self) -> bool:
        return self.acquired or self.validated_at is not None


class LearnerState(StateModel):
    """Tout ce dont `plan_next_call` a besoin pour choisir l'appel suivant.

    - `cefr_level` : niveau CECR actuel du profil. Les unités des niveaux au-dessus restent
      fermées tant que l'examen de passage n'est pas réussi.
    - `history` : appels du programme déjà notés, dans l'ordre chronologique.
    - `units` : avancement des unités validées ou acquises (clé : id d'unité).
    - `review_cards` : cartes de révision d'app/srs (erreurs et vocabulaire), pour
      `{{repasos}}`.
    """

    cefr_level: CefrLevel = "A1"
    history: tuple[CallRecord, ...] = ()
    units: dict[str, UnitProgress] = Field(default_factory=dict)
    review_cards: tuple[SrsCard, ...] = ()

    def progress(self, unit_id: str) -> UnitProgress:
        return self.units.get(unit_id) or UnitProgress(unit_id=unit_id)

    def is_validated(self, unit_id: str) -> bool:
        return self.progress(unit_id).validated
