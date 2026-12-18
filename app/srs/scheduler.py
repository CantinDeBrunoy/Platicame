"""Planification des révisions (algorithme FSRS) et choix des éléments à revoir.

Algorithme : FSRS, via la bibliothèque `fsrs` (PyPI, licence MIT), avec ses paramètres par
défaut (rétention visée 90 %, étapes d'apprentissage 1 min puis 10 min, réapprentissage
10 min). Le « fuzzing » (petit aléa ajouté aux intervalles pour étaler la charge) est
désactivé : avec un seul apprenant il n'apporte rien et il rendrait les tests aléatoires.

Notation :
- écran Révisions : « je savais » → GOOD, « je ne savais pas » → AGAIN (`answer`) ;
- pendant un appel : réutilisation correcte → GOOD, fautive → AGAIN, et pour une carte
  erreur le compteur d'occurrences augmente (`call_usage`).

Nouvelle détection d'une erreur qui a déjà sa carte : quand le correcteur relève une erreur
dont la clé (`card.key`) correspond à une carte existante, on ne crée pas de deuxième carte :
on appelle `record_occurrence(card, now)` (équivalent de `call_usage(card, False, now)`),
qui compte une occurrence de plus et ramène la carte en révision rapide.

Horloge : si `now` est antérieur à la dernière révision (horloge déréglée, événements
traités dans le désordre), on journalise un avertissement et on planifie comme si la
révision avait lieu à l'instant de la dernière révision : `last_review` ne recule jamais.
"""

import logging
import math
from collections.abc import Iterable
from datetime import datetime, timedelta
from enum import IntEnum

import fsrs

from app.srs.cards import EXCLUDED_CATEGORIES, CardState, SrsCard, to_utc

logger = logging.getLogger(__name__)

# Nombre maximal d'éléments glissés dans un appel.
MAX_CALL_ITEMS = 3

# Poids du score de priorité de `pick_for_call` (voir `priority`).
OVERDUE_RATIO_CAP = 10.0
FREQUENCY_WEIGHT = 1.5
LAPSE_WEIGHT = 0.5


class Rating(IntEnum):
    """Note d'une révision (mêmes valeurs que fsrs.Rating)."""

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


_SCHEDULER = fsrs.Scheduler(enable_fuzzing=False)

_TO_FSRS_STATE: dict[CardState, fsrs.State] = {
    "learning": fsrs.State.Learning,
    "review": fsrs.State.Review,
    "relearning": fsrs.State.Relearning,
}
_FROM_FSRS_STATE: dict[fsrs.State, CardState] = {v: k for k, v in _TO_FSRS_STATE.items()}


def _to_fsrs(card: SrsCard) -> fsrs.Card:
    # card_id fixé : sinon fsrs le tire de l'horloge (et attend 1 ms).
    return fsrs.Card(
        card_id=0,
        state=_TO_FSRS_STATE[card.state],
        step=card.step,
        stability=card.stability,
        difficulty=card.difficulty,
        due=card.due,
        last_review=card.last_review,
    )


def schedule(card: SrsCard, rating: Rating, now: datetime) -> SrsCard:
    """Applique une révision notée `rating` à l'instant `now` et renvoie la nouvelle carte.

    La carte reçue n'est pas modifiée. `now` doit avoir un fuseau horaire. Si `now` précède
    la dernière révision, on garde l'instant de la dernière révision (avertissement journalisé).
    """
    now = to_utc(now)
    if card.last_review is not None and now < card.last_review:
        logger.warning(
            "révision datée du %s, avant la dernière révision (%s) : date ramenée à celle-ci",
            now.isoformat(),
            card.last_review.isoformat(),
        )
        now = card.last_review
    rating = Rating(rating)
    reviewed, _log = _SCHEDULER.review_card(_to_fsrs(card), fsrs.Rating(rating.value), now)
    lapsed = rating is Rating.AGAIN and card.state == "review"
    return card.model_copy(
        update={
            "state": _FROM_FSRS_STATE[reviewed.state],
            "step": reviewed.step,
            "stability": reviewed.stability,
            "difficulty": reviewed.difficulty,
            "due": to_utc(reviewed.due),
            "last_review": to_utc(reviewed.last_review),
            "reps": card.reps + 1,
            "lapses": card.lapses + (1 if lapsed else 0),
        }
    )


def answer(card: SrsCard, knew: bool, now: datetime) -> SrsCard:
    """Réponse depuis l'écran Révisions (POST /api/reviews/:id/answer {knew})."""
    return schedule(card, Rating.GOOD if knew else Rating.AGAIN, now)


def call_usage(card: SrsCard, correct: bool, now: datetime) -> SrsCard:
    """Notation automatique : l'apprenant a réutilisé l'élément pendant un appel.

    Correct → GOOD. Fautif → AGAIN, et une occurrence de plus pour une carte erreur
    (l'erreur a été commise une fois de plus).
    """
    updated = schedule(card, Rating.GOOD if correct else Rating.AGAIN, now)
    if not correct and updated.kind == "error":
        updated = updated.model_copy(update={"occurrences": updated.occurrences + 1})
    return updated


def record_occurrence(card: SrsCard, now: datetime) -> SrsCard:
    """Enregistre une nouvelle détection d'une erreur qui a déjà sa carte (même `key`).

    Équivaut à `call_usage(card, False, now)` : une occurrence de plus, notation AGAIN.
    """
    return call_usage(card, False, now)


def _eligible(card: SrsCard) -> bool:
    # Garde-fou : une carte d'une catégorie exclue n'est jamais proposée.
    return card.category not in EXCLUDED_CATEGORIES


def due(cards: Iterable[SrsCard], now: datetime) -> list[SrsCard]:
    """Cartes dues à `now` (échéance passée ou égale), de la plus en retard à la moins."""
    now = to_utc(now)
    result = [c for c in cards if _eligible(c) and c.due <= now]
    result.sort(key=lambda c: (c.due, c.key))
    return result


def priority(card: SrsCard, now: datetime) -> float:
    """Score de priorité d'une carte pour un appel : plus il est grand, plus elle passe tôt.

    score = min(retard relatif, 10) + 1,5 × log2(occurrences) + 0,5 × oublis
    - retard relatif : retard divisé par l'intervalle prévu (au moins un jour). Une carte
      prévue à 2 jours et en retard de 2 jours compte autant qu'une carte prévue à
      30 jours et en retard de 30 jours ;
    - occurrences : une erreur commise 4 fois gagne 3 points, une erreur unique 0 ;
    - oublis : les cartes souvent oubliées remontent un peu.
    """
    now = to_utc(now)
    one_day = timedelta(days=1)
    interval = card.due - card.last_review if card.last_review else one_day
    overdue = max(now - card.due, timedelta(0))
    ratio = min(overdue / max(interval, one_day), OVERDUE_RATIO_CAP)
    return ratio + FREQUENCY_WEIGHT * math.log2(card.occurrences) + LAPSE_WEIGHT * card.lapses


def pick_for_call(
    cards: Iterable[SrsCard], now: datetime, max_items: int = MAX_CALL_ITEMS
) -> list[SrsCard]:
    """Choisit 1 à `max_items` (au plus 3) éléments à glisser dans un appel.

    - Parmi les cartes dues, on prend les meilleurs scores de `priority`, en évitant deux
      erreurs de la même catégorie tant qu'il reste d'autres candidats.
    - Si rien n'est dû, on prend une seule carte : celle dont l'échéance est la plus proche,
      pour que l'appel ait quand même un élément à revoir.
    - Liste vide seulement s'il n'y a aucune carte.
    """
    if max_items < 1:
        raise ValueError("max_items doit valoir au moins 1")
    limit = min(max_items, MAX_CALL_ITEMS)
    now = to_utc(now)
    candidates = [c for c in cards if _eligible(c)]
    due_cards = [c for c in candidates if c.due <= now]

    if not due_cards:
        if not candidates:
            return []
        return [min(candidates, key=lambda c: (c.due, -priority(c, now), c.key))]

    ranked = sorted(due_cards, key=lambda c: (-priority(c, now), c.due, c.key))
    chosen: list[SrsCard] = []
    skipped: list[SrsCard] = []
    seen_categories = set()
    for card in ranked:
        if len(chosen) == limit:
            break
        if card.category is not None and card.category in seen_categories:
            skipped.append(card)
            continue
        chosen.append(card)
        if card.category is not None:
            seen_categories.add(card.category)
    for card in skipped:
        if len(chosen) == limit:
            break
        chosen.append(card)
    return chosen
