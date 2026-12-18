"""Assemblage des textes de l'examinateur à partir de `prompts/02_examinador.md`.

Tout passe par `app.prompts` (load_block, render) : le fichier de prompts reste la source de
vérité, et `render` lève une erreur si une variable {{…}} reste sans valeur.
"""

from functools import lru_cache
from typing import get_args

from app.prompts import load_block, render
from app.shared.types import ExamSectionId, ExamType

PROMPT_FILE = "02_examinador.md"

SECTION_ORDER: tuple[ExamSectionId, ...] = get_args(ExamSectionId)
SECTION_DURATIONS: dict[ExamSectionId, int] = {
    "charla": 180,
    "comprension": 240,
    "gramatica": 300,
    "rol": 240,
    "opinion": 240,
}
SECTION_HEADINGS: dict[ExamSectionId, str] = {
    "charla": "1. `charla` — Conversation d'échauffement (3 min)",
    "comprension": "2. `comprension` — Compréhension orale (4 min)",
    "gramatica": "3. `gramatica` — Grammaire en contexte (5 min)",
    "rol": "4. `rol` — Jeu de rôle (4 min)",
    "opinion": "5. `opinion` — Opinion et argumentation (4 min)",
}
HEADING_SYSTEM = "Prompt système"
HEADING_LEVEL_UP = "Spécificités de l'examen de passage (`level_up`)"
HEADING_TRANSITION = "Changement d'épreuve"
HEADING_START = "Début de l'examen"
HEADING_SILENCE = "Silence de l'élève"
HEADING_PHRASES = "Phrases fixes dites par le code"
HEADING_JUDGE = "Juge de l'escalier adaptatif"

DEFAULT_ACCENT = "latinoamericano neutro"


def _block(heading: str) -> str:
    return load_block(PROMPT_FILE, heading)


def system_prompt(
    *,
    name: str,
    accent: str,
    exam_type: ExamType,
    section: ExamSectionId,
    remaining_sec: int,
    estimated_level: str,
    target_level: str | None = None,
    story_text: str | None = None,
    previous_section: ExamSectionId | None = None,
) -> str:
    """Prompt système complet d'un tour de Profe.

    - `estimated_level` : niveau à utiliser pour adapter le langage (`{{nivel_estimado}}`) ;
      en examen de passage, c'est le niveau visé ;
    - `target_level` : niveau CECR visé (examen de passage seulement, ex. « B2 ») ;
    - `story_text` : histoire de la compréhension (questions de suivi) ;
    - `previous_section` : donné pour le tour qui ferme une épreuve et ouvre `section`.
    """
    instructions = render(
        _block(SECTION_HEADINGS[section]),
        nivel_estimado=estimated_level,
        historia=story_text or "",
    )
    prompt = render(
        _block(HEADING_SYSTEM),
        nombre=name,
        acento=accent,
        tipo_examen=exam_type,
        seccion=section,
        tiempo_restante=max(0, int(remaining_sec)),
        nivel_estimado=estimated_level,
        instrucciones_seccion=instructions,
    )
    if exam_type == "level_up":
        if not target_level:
            raise ValueError("Un examen de passage demande un niveau visé.")
        prompt += "\n\n" + render(_block(HEADING_LEVEL_UP), nivel_objetivo=target_level)
    if previous_section is not None:
        prompt += "\n\n" + render(
            _block(HEADING_TRANSITION), seccion_anterior=previous_section
        )
    return prompt


@lru_cache
def stage_direction(kind: str) -> str:
    """Indication de mise en scène envoyée comme message « utilisateur » (« start » ou
    « silence »)."""
    return _block({"start": HEADING_START, "silence": HEADING_SILENCE}[kind])


@lru_cache
def _phrase_table() -> dict[str, str]:
    table: dict[str, str] = {}
    for line in _block(HEADING_PHRASES).splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            table[key.strip()] = value.strip()
    return table


def phrase(key: str, **variables: object) -> str:
    """Phrase fixe dite par le code (bloc « Phrases fixes »), variables remplies."""
    return render(_phrase_table()[key], **variables)


def phrase_variants(key: str) -> list[str]:
    """Variantes d'une phrase fixe séparées par « | » (ex. `acuse`)."""
    return [v.strip() for v in phrase(key).split("|") if v.strip()]


def judge_prompt(*, section: ExamSectionId, question: str, answer: str, indicators: str) -> str:
    """Prompt système du juge de l'escalier (le niveau estimé courant n'y figure pas : le juge
    ne doit pas s'y ancrer)."""
    return render(
        _block(HEADING_JUDGE),
        seccion=section,
        pregunta=question,
        respuesta=answer,
        indicadores=indicators,
    )
