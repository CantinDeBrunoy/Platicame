"""Répétition espacée des erreurs et du vocabulaire (T06).

Logique pure, sans base de données ni réseau. Usage type :

    card = new_error_card(error_item, now)        # None pour variante_espana
    state_json = card.to_json()                   # rangé par T02 dans reviews.card_state
    card = SrsCard.from_json(state_json)
    card = answer(card, knew=True, now=now)       # écran Révisions
    card = call_usage(card, correct=False, now=now)  # réutilisation pendant un appel
    card = record_occurrence(card, now)           # même erreur (même card.key) revue
    a_revoir = due(cards, now)
    pour_l_appel = pick_for_call(cards, now)      # 1 à 3 cartes
    repasos(pour_l_appel)                         # → {{repasos}}
    recurrent_errors({"ser_estar": 5, "por_para": 2})  # → {{errores_recurrentes}}
"""

from app.srs.cards import (
    EXCLUDED_CATEGORIES,
    ErrorContent,
    SrsCard,
    VocabContent,
    new_error_card,
    new_vocab_card,
)
from app.srs.prompting import recurrent_errors, repasos
from app.srs.scheduler import (
    MAX_CALL_ITEMS,
    Rating,
    answer,
    call_usage,
    due,
    pick_for_call,
    priority,
    record_occurrence,
    schedule,
)

__all__ = [
    "EXCLUDED_CATEGORIES",
    "MAX_CALL_ITEMS",
    "ErrorContent",
    "Rating",
    "SrsCard",
    "VocabContent",
    "answer",
    "call_usage",
    "due",
    "new_error_card",
    "new_vocab_card",
    "pick_for_call",
    "priority",
    "record_occurrence",
    "recurrent_errors",
    "repasos",
    "schedule",
]
