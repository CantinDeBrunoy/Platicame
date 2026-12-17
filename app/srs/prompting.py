"""Chaînes injectées dans le prompt du tuteur : {{errores_recurrentes}} et {{repasos}}.

Le prompt du tuteur est en espagnol (prompts/04_tutor.md), donc les libellés aussi.
"""

import logging
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Protocol

from app.shared.types import ErrorCategory
from app.srs.cards import EXCLUDED_CATEGORIES, ErrorContent, SrsCard

logger = logging.getLogger(__name__)

# Texte quand il n'y a rien à dire, pour ne pas laisser une ligne vide dans le prompt.
NO_RECURRENT_ERRORS = "ninguno por ahora"
NO_REVIEWS = "nada en particular"

# Libellés courts, compréhensibles par le tuteur. `otro` n'a pas de libellé : trop vague
# pour être travaillé ; `variante_espana` n'est pas une erreur.
CATEGORY_LABELS_ES: dict[ErrorCategory, str] = {
    ErrorCategory.SER_ESTAR: "ser/estar",
    ErrorCategory.POR_PARA: "por/para",
    ErrorCategory.PRETERITO_IMPERFECTO: "pretérito indefinido/imperfecto",
    ErrorCategory.PRETERITO_PERFECTO: "pretérito perfecto en vez del indefinido",
    ErrorCategory.SUBJUNTIVO: "subjuntivo",
    ErrorCategory.CONDICIONAL: "condicional y frases con si",
    ErrorCategory.CONJUGACION: "conjugación",
    ErrorCategory.CONCORDANCIA: "concordancia de género y número",
    ErrorCategory.ARTICULOS: "artículos",
    ErrorCategory.PREPOSICIONES: "preposiciones",
    ErrorCategory.PRONOMBRES: "pronombres",
    ErrorCategory.GUSTAR: "verbos como gustar",
    ErrorCategory.IMPERATIVO: "imperativo",
    ErrorCategory.ORDEN_PALABRAS: "orden de las palabras",
    ErrorCategory.FALSOS_AMIGOS: "falsos amigos",
    ErrorCategory.GALICISMO: "galicismos",
    ErrorCategory.LEXICO_IMPRECISO: "léxico impreciso",
    ErrorCategory.REGISTRO: "registro formal o informal",
    ErrorCategory.USO_FRANCES: "palabras en francés",
}

# Catégories jamais listées comme erreurs récurrentes.
SKIPPED_IN_RECURRENT: frozenset[ErrorCategory] = EXCLUDED_CATEGORIES | {ErrorCategory.OTRO}


class _HasCategory(Protocol):
    @property
    def category(self) -> ErrorCategory | str | None: ...


ErrorStats = Mapping[ErrorCategory | str, int] | Iterable[_HasCategory]


def _count(error_stats: ErrorStats) -> Counter[ErrorCategory]:
    """Ramène les statistiques à un compteur par catégorie (catégories inconnues ignorées)."""
    if isinstance(error_stats, Mapping):
        raw = list(error_stats.items())
    else:
        # Une SrsCard compte pour ses occurrences (erreur commise plusieurs fois) ;
        # un ErrorItem ou un CorrectorError compte pour une.
        raw = [
            (item.category, getattr(item, "occurrences", 1))
            for item in error_stats
            if item.category is not None
        ]
    counts: Counter[ErrorCategory] = Counter()
    for category, count in raw:
        try:
            counts[ErrorCategory(category)] += count
        except ValueError:
            logger.warning("catégorie d'erreur inconnue ignorée : %r", category)
    return counts


def recurrent_errors(error_stats: ErrorStats, top_n: int = 3, min_count: int = 2) -> str:
    """Produit la chaîne de {{errores_recurrentes}}, ex. « ser/estar, por/para ».

    `error_stats` est soit un dictionnaire catégorie → nombre d'erreurs (codes de
    ErrorCategory ou chaînes équivalentes), soit une liste d'objets ayant un attribut
    `category` (ErrorItem, CorrectorError : un chacun ; SrsCard : son nombre d'occurrences).

    On garde les `top_n` catégories les plus fréquentes commises au moins `min_count` fois,
    sans variante_espana ni otro. Égalité : ordre de la liste partagée des catégories.
    """
    if top_n < 1:
        return NO_RECURRENT_ERRORS
    counts = _count(error_stats)
    order = {category: i for i, category in enumerate(ErrorCategory)}
    ranked = sorted(
        (
            category
            for category, count in counts.items()
            if count >= min_count and category not in SKIPPED_IN_RECURRENT
        ),
        key=lambda category: (-counts[category], order[category]),
    )
    labels = [CATEGORY_LABELS_ES[category] for category in ranked[:top_n]]
    return ", ".join(labels) if labels else NO_RECURRENT_ERRORS


def repasos(cards: Iterable[SrsCard]) -> str:
    """Produit la chaîne de {{repasos}}, ex. « «agotado», «estoy cansado» ».

    On cite ce que l'apprenant doit réutiliser : la forme correcte d'une erreur, ou le mot.
    Typiquement appelée sur le résultat de `pick_for_call`.
    """
    items: list[str] = []
    for card in cards:
        if isinstance(card.content, ErrorContent) and card.content.category in EXCLUDED_CATEGORIES:
            continue
        text = card.target.strip()
        if text and f"«{text}»" not in items:
            items.append(f"«{text}»")
    return ", ".join(items) if items else NO_REVIEWS
