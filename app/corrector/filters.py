"""Filtres du correcteur : remarques LanguageTool, normalisation et recherche des fragments.

Le texte analysé est une transcription de parole (Whisper) : orthographe, accents écrits,
majuscules et ponctuation ne viennent pas de l'élève. On ne garde donc de LanguageTool que
ses règles de grammaire, et on compare les fragments sans tenir compte de ces détails.
"""

import re
import unicodedata
from collections.abc import Iterable

from app.corrector.languagetool import LTMatch

# Catégories de règles de grammaire de LanguageTool pour l'espagnol (fichier grammar.xml).
# Tout le reste est écarté : TYPOS, MISSPELLING, MULTITOKEN_SPELLING, DIACRITICS*, CASING,
# PUNCTUATION, TYPOGRAPHY, ACCURATE_TYPOGRAPHY, et les catégories de style ou de confusion
# de mots écrits (CONFUSIONS*, CONTEXT, REDUNDANCIES, REPETITIONS*, ...).
GRAMMAR_CATEGORIES: frozenset[str] = frozenset(
    {"GRAMMAR", "AGREEMENT_NOUNS", "AGREEMENT_VERBS", "PREPOSITIONS"}
)
# Types de problème qui trahissent une remarque d'écrit, même dans une catégorie de grammaire.
WRITTEN_ISSUE_TYPES: frozenset[str] = frozenset({"misspelling", "typographical", "whitespace"})

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES_RE = re.compile(r"\s+")


def strip_accents(text: str) -> str:
    """Retire les accents (« está » → « esta ») mais garde le ñ."""
    decomposed = unicodedata.normalize("NFD", text)
    kept = []
    for i, char in enumerate(decomposed):
        if unicodedata.combining(char):
            # Le tilde de « ñ » se distingue à l'oral : on le garde.
            if char == "̃" and i > 0 and decomposed[i - 1] in "nN":
                kept.append(char)
            continue
        kept.append(char)
    return unicodedata.normalize("NFC", "".join(kept))


def normalize(text: str) -> str:
    """Forme comparable d'un texte oral : minuscules, sans accents ni ponctuation, espaces
    réduits."""
    text = strip_accents(text.casefold())
    text = _PUNCT_RE.sub(" ", text)
    return _SPACES_RE.sub(" ", text).strip()


def _normalized_with_map(text: str) -> tuple[str, list[int]]:
    """Normalise `text` caractère par caractère et renvoie, pour chaque caractère du résultat,
    sa position dans le texte d'origine (pour retrouver un fragment dans la phrase brute)."""
    out: list[str] = []
    positions: list[int] = []
    previous_space = True
    for index, char in enumerate(text):
        folded = normalize(char) if not char.isspace() else ""
        if not folded:
            # Ponctuation ou espace : un seul espace dans la forme normalisée.
            if not previous_space:
                out.append(" ")
                positions.append(index)
                previous_space = True
            continue
        for piece in folded:
            out.append(piece)
            positions.append(index)
        previous_space = False
    while out and out[-1] == " ":
        out.pop()
        positions.pop()
    return "".join(out), positions


def find_fragment(fragment: str, sentence: str) -> tuple[int, int] | None:
    """Cherche `fragment` dans `sentence`, mots entiers, sans tenir compte des majuscules,
    accents ni ponctuation. Renvoie l'intervalle [début, fin[ dans la phrase d'origine, ou None.

    C'est le « filtre de confiance » : un `original` introuvable a été inventé par le modèle.
    """
    wanted = normalize(fragment)
    if not wanted:
        return None
    haystack, positions = _normalized_with_map(sentence)
    pattern = re.compile(r"(?<!\w)" + re.escape(wanted) + r"(?!\w)")
    match = pattern.search(haystack)
    if match is None:
        return None
    return positions[match.start()], positions[match.end() - 1] + 1


def is_grammar_match(match: LTMatch, text: str) -> bool:
    """Vrai si la remarque LanguageTool porte sur la grammaire (et pas sur l'écrit)."""
    if match.category_id not in GRAMMAR_CATEGORIES:
        return False
    if match.issue_type in WRITTEN_ISSUE_TYPES:
        return False
    # Une suggestion qui ne change que les accents, la casse ou la ponctuation est traitée comme
    # une remarque d'écrit. Limite connue : « trabajo » → « trabajó » s'entend (accent tonique)
    # mais est écarté aussi, car les accents de la transcription ne sont pas fiables.
    fragment = normalize(match.fragment(text))
    if match.replacements and all(normalize(r) == fragment for r in match.replacements):
        return False
    return True


def filter_grammar(matches: Iterable[LTMatch], text: str) -> list[LTMatch]:
    """Ne garde que les remarques de grammaire."""
    return [m for m in matches if is_grammar_match(m, text)]


def format_for_prompt(matches: Iterable[LTMatch], text: str) -> str:
    """Met les remarques filtrées en forme pour la variable {{languagetool}} du prompt."""
    lines = []
    for match in matches:
        line = f"- «{match.fragment(text)}»: {match.message}"
        if match.replacements:
            line += " Sugerencia: " + " / ".join(f"«{r}»" for r in match.replacements)
        lines.append(line)
    return "\n".join(lines) if lines else "(ninguna)"
