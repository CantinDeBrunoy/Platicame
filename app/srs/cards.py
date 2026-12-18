"""Modèle de carte de révision : erreur récurrente ou vocabulaire.

Une carte regroupe son contenu (ce qu'on révise) et son état de planification FSRS
(stabilité, difficulté, échéance…). Elle se sérialise entièrement en JSON avec
`to_json()` / `from_json()` : c'est ce JSON que T02 range dans la colonne `card_state`
de la table reviews. Ce module ne fait aucun accès à la base.

Toutes les dates sont en UTC : une date avec un autre fuseau est convertie en UTC,
une date sans fuseau est refusée (ValueError).
"""

import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.shared.types import CorrectorError, ErrorCategory, ErrorItem, VocabItem

# Version du format JSON des cartes, pour pouvoir migrer plus tard. Une version inconnue
# est refusée au chargement (ValidationError).
CARD_FORMAT_VERSION = 1
CardFormatVersion = Literal[1]

# Catégories qui ne créent jamais de carte : les formes d'Espagne ne sont pas des erreurs.
EXCLUDED_CATEGORIES: frozenset[ErrorCategory] = frozenset({ErrorCategory.VARIANTE_ESPANA})


def to_utc(value: datetime) -> datetime:
    """Convertit une date avec fuseau horaire en UTC ; refuse une date sans fuseau."""
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("la date doit avoir un fuseau horaire (ex. datetime.now(UTC))")
    return value.astimezone(UTC)


UtcDatetime = Annotated[AwareDatetime, AfterValidator(to_utc)]

# États FSRS (mêmes noms que fsrs.State, en minuscules).
CardState = Literal["learning", "review", "relearning"]


class ErrorContent(BaseModel):
    """Contenu d'une carte « erreur » : la forme fautive, la forme correcte et l'explication."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["error"] = "error"
    category: ErrorCategory
    wrong: str
    correct: str
    explanation_fr: str

    @field_validator("category")
    @classmethod
    def _not_excluded(cls, value: ErrorCategory) -> ErrorCategory:
        if value in EXCLUDED_CATEGORIES:
            raise ValueError(f"la catégorie {value.value} ne crée pas de carte de révision")
        return value


class VocabContent(BaseModel):
    """Contenu d'une carte « vocabulaire » : un VocabItem du contrat d'API."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["vocab"] = "vocab"
    item: VocabItem


CardContent = Annotated[ErrorContent | VocabContent, Field(discriminator="kind")]


class SrsCard(BaseModel):
    """Une carte de révision espacée (contenu + état FSRS).

    - `id` : identifiant libre laissé à l'appelant (par exemple l'id de la ligne reviews) ;
      le module n'en a pas besoin et ne le remplit jamais.
    - `occurrences` : nombre de fois où l'erreur a été commise (1 à la création, +1 à chaque
      réutilisation fautive pendant un appel). Sert à prioriser les erreurs fréquentes.
    - `reps` / `lapses` : nombre de révisions, et nombre d'oublis d'une carte déjà apprise.
    - Les cartes sont immuables en pratique : les fonctions de planification renvoient
      une nouvelle carte au lieu de modifier celle reçue.
    """

    model_config = ConfigDict(extra="forbid")

    version: CardFormatVersion = CARD_FORMAT_VERSION
    id: str | None = None
    content: CardContent
    created_at: UtcDatetime

    # État FSRS
    state: CardState = "learning"
    step: int | None = 0
    stability: float | None = None
    difficulty: float | None = None
    due: UtcDatetime
    last_review: UtcDatetime | None = None

    # Compteurs
    reps: int = Field(default=0, ge=0)
    lapses: int = Field(default=0, ge=0)
    occurrences: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _check_fsrs_state(self) -> "SrsCard":
        """Refuse un état FSRS incohérent dès le chargement, au lieu de planter dans schedule.

        - stabilité et difficulté sont toutes deux absentes (carte neuve, état learning
          seulement) ou toutes deux présentes ;
        - step ≥ 0 en learning et relearning, None en review ;
        - stabilité > 0, difficulté entre 1 et 10.
        """
        fresh = self.stability is None and self.difficulty is None
        if fresh and self.state != "learning":
            raise ValueError(f"état {self.state} sans stabilité ni difficulté")
        if not fresh and (self.stability is None or self.difficulty is None):
            raise ValueError("stabilité et difficulté doivent être renseignées ensemble")
        if self.state == "review":
            if self.step is not None:
                raise ValueError("step doit valoir None en état review")
        elif self.step is None or self.step < 0:
            raise ValueError(f"step doit être un entier ≥ 0 en état {self.state}")
        if self.stability is not None and not self.stability > 0:
            raise ValueError("la stabilité doit être strictement positive")
        if self.difficulty is not None and not 1 <= self.difficulty <= 10:
            raise ValueError("la difficulté doit être comprise entre 1 et 10")
        return self

    # -- Sérialisation -----------------------------------------------------

    def to_json(self) -> str:
        """Sérialise la carte en JSON (contenu + état), pour la colonne `card_state`."""
        return self.model_dump_json()

    @classmethod
    def from_json(cls, data: str | bytes) -> "SrsCard":
        """Reconstruit une carte depuis son JSON. Lève une ValidationError si invalide."""
        return cls.model_validate_json(data)

    # -- Aides ---------------------------------------------------------------

    @property
    def kind(self) -> Literal["error", "vocab"]:
        return self.content.kind

    @property
    def category(self) -> ErrorCategory | None:
        """Catégorie de l'erreur, ou None pour une carte vocabulaire."""
        return self.content.category if isinstance(self.content, ErrorContent) else None

    @property
    def key(self) -> str:
        """Clé stable pour repérer les doublons : la même erreur ou le même mot.

        Erreur : catégorie + forme correcte normalisée. Vocabulaire : mot normalisé.
        """
        if isinstance(self.content, ErrorContent):
            return f"error:{self.content.category.value}:{normalize(self.content.correct)}"
        return f"vocab:{normalize(self.content.item.word)}"

    @property
    def target(self) -> str:
        """Ce que l'apprenant doit réutiliser : la forme correcte ou le mot."""
        if isinstance(self.content, ErrorContent):
            return self.content.correct
        return self.content.item.word


_SPACES = re.compile(r"\s+")
_EDGE_PUNCTUATION = ".,;:!?¡¿…«»\"'“”() "


def normalize(text: str) -> str:
    """Normalise un texte pour comparer deux formes : minuscules, espaces et ponctuation."""
    return _SPACES.sub(" ", text.casefold()).strip(_EDGE_PUNCTUATION)


def new_error_card(error: ErrorItem | CorrectorError, now: datetime) -> SrsCard | None:
    """Crée une carte pour une erreur du correcteur, due immédiatement.

    Renvoie None pour les catégories exclues (variante_espana) : ce ne sont pas des erreurs.
    Accepte un ErrorItem (contrat d'API) ou directement une sortie du correcteur.
    """
    if error.category in EXCLUDED_CATEGORIES:
        return None
    explanation = (
        error.explanation_fr if isinstance(error, ErrorItem) else error.explanationFr
    )
    now = to_utc(now)
    content = ErrorContent(
        category=error.category,
        wrong=error.original,
        correct=error.correction,
        explanation_fr=explanation,
    )
    return SrsCard(content=content, created_at=now, due=now)


def new_vocab_card(item: VocabItem, now: datetime) -> SrsCard:
    """Crée une carte pour un mot de vocabulaire, due immédiatement."""
    now = to_utc(now)
    return SrsCard(content=VocabContent(item=item), created_at=now, due=now)
