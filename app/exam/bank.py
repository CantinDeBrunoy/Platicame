"""Banque d'histoires de l'épreuve de compréhension (`data/comprension/<niveau>.json`).

Chaque fichier contient une liste d'histoires originales de 60 à 120 mots, au niveau CECR du
nom de fichier (A1 à C1), avec 3 questions : une de donnée littérale, une de séquence ou de
cause, une d'inférence. Pour chaque question :
- `respuesta` : la réponse attendue, en clair (pour l'évaluateur et pour un humain) ;
- `claves` : les mots-clés qui permettent de compter la réponse comme juste, en code. C'est une
  liste d'alternatives ; chaque alternative est une liste de RADICAUX (minuscules, sans accents)
  qui doivent tous commencer un mot de la réponse de l'élève. Un radical précédé de `=` doit
  être le mot entier. Ex. `[["=no", "lleg"], ["tarde"]]` accepte « no llegó » ou « llegó
  tarde », mais pas « llegó en la noche ».
  Un radical sans `=` fait au moins 4 lettres (« car » prendrait aussi « carro », « tio »
  prendrait « tiempo ») ; un mot court ou trop général se met en mot entier ou en paire.
  Aucune clé ne doit accepter une réponse vide de sens (« no sé », « no entiendo nada »,
  « no recuerdo la historia »…) : le test de format le vérifie sur toute la banque.

Le comptage est volontairement simple : il sert à `aciertos_comprension` (indicateur de
l'évaluateur de T04), pas à noter seul la compréhension.
"""

import json
import random
import re
import unicodedata
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.shared.types import CefrLevel

BANK_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "comprension"
BANK_LEVELS: tuple[CefrLevel, ...] = ("A1", "A2", "B1", "B2", "C1")
MIN_WORDS = 60
MAX_WORDS = 120
MIN_STEM_LETTERS = 4
WHOLE_WORD = "="

QuestionType = Literal["literal", "secuencia", "causa", "inferencia"]

_TOKEN_RE = re.compile(r"[a-z]+")


class Question(BaseModel):
    """Une question sur l'histoire, avec sa réponse attendue et ses mots-clés."""

    tipo: QuestionType
    pregunta: str
    respuesta: str
    claves: list[list[str]] = Field(min_length=1)


class Story(BaseModel):
    """Une histoire de la banque."""

    id: str
    nivel: CefrLevel
    texto: str
    preguntas: list[Question] = Field(min_length=3, max_length=3)

    @property
    def word_count(self) -> int:
        return len(self.texto.split())


def normalize(text: str) -> list[str]:
    """Mots en minuscules, sans accents ni tilde (« Niños » → « ninos »)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    ascii_text = "".join(c for c in decomposed if not unicodedata.combining(c))
    return _TOKEN_RE.findall(ascii_text)


def is_correct(answer: str, question: Question) -> bool:
    """Vrai si la réponse contient tous les radicaux d'au moins une alternative de `claves`."""
    tokens = normalize(answer)
    for alternative in question.claves:
        if all(any(_matches(tok, stem) for tok in tokens) for stem in alternative):
            return True
    return False


def _matches(token: str, stem: str) -> bool:
    if stem.startswith(WHOLE_WORD):
        return token == stem[len(WHOLE_WORD) :]
    return token.startswith(stem)


def bank_level(level: str) -> CefrLevel:
    """Niveau de banque pour un niveau ou un sous-niveau : « B1.2 » → « B1 », « C2.1 » → « C1 »
    (pas d'histoires C2 : le niveau C1 est le plus haut de la banque)."""
    cefr = level.split(".")[0]
    if cefr == "C2":
        return "C1"
    if cefr not in BANK_LEVELS:
        raise ValueError(f"Niveau inconnu pour la banque de compréhension : {level!r}")
    return cefr  # type: ignore[return-value]


@lru_cache
def load_level(level: CefrLevel, bank_dir: Path = BANK_DIR) -> tuple[Story, ...]:
    """Histoires d'un niveau de la banque (fichier `<niveau>.json`)."""
    path = bank_dir / f"{level}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(Story.model_validate(item) for item in raw)


def load_bank(bank_dir: Path = BANK_DIR) -> dict[CefrLevel, tuple[Story, ...]]:
    """Toute la banque, par niveau."""
    return {level: load_level(level, bank_dir) for level in BANK_LEVELS}


def find_story(story_id: str, bank_dir: Path = BANK_DIR) -> Story:
    """Histoire par identifiant (toute la banque est parcourue)."""
    for stories in load_bank(bank_dir).values():
        for story in stories:
            if story.id == story_id:
                return story
    raise KeyError(f"Histoire inconnue : {story_id!r}")


def choose_story(
    level: str,
    rng: random.Random | None = None,
    exclude: Sequence[str] = (),
    bank_dir: Path = BANK_DIR,
) -> Story:
    """Tire une histoire du niveau donné (sous-niveau accepté), en évitant les `exclude`
    (histoires déjà entendues par l'élève) tant qu'il en reste."""
    stories = load_level(bank_level(level), bank_dir)
    fresh = [s for s in stories if s.id not in exclude] or list(stories)
    return (rng or random.Random()).choice(fresh)
