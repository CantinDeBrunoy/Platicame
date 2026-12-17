"""Chargement des prompts depuis prompts/*.md, la source de vérité (on ne les duplique pas).

Exemple :
    template = load_block("04_tutor.md", "Prompt de base")
    texte = render(template, nombre="Léa", nivel="B1.1", ...)
"""

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*```")
_VARIABLE_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")


class PromptError(LookupError):
    """Section ou bloc de code introuvable dans un fichier de prompts."""


class MissingVariableError(KeyError):
    """Une ou plusieurs variables {{...}} du template n'ont pas reçu de valeur."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__(f"Variables non remplies dans le prompt : {', '.join(missing)}")

    def __str__(self) -> str:
        return self.args[0]


def load_block(filename: str, heading: str, prompts_dir: Path | None = None) -> str:
    """Renvoie le contenu du premier bloc de code ``` situé sous le titre markdown donné.

    `heading` est le texte du titre, sans les « # » (ex. « `free` — Conversation libre »).
    La recherche s'arrête au titre suivant de même niveau ou de niveau supérieur ; les
    sous-sections sont donc incluses. Les lignes à l'intérieur des blocs de code ne sont
    jamais prises pour des titres. Si plusieurs titres sont identiques, le premier l'emporte.
    """
    path = (prompts_dir or PROMPTS_DIR) / filename
    if not path.is_file():
        raise PromptError(f"Fichier de prompts introuvable : {path}")
    lines = path.read_text(encoding="utf-8").splitlines()
    wanted = heading.strip().lstrip("#").strip()

    in_fence = False
    section_level: int | None = None  # niveau du titre trouvé, None tant qu'on ne l'a pas
    block: list[str] | None = None  # lignes du bloc en cours de lecture

    for line in lines:
        if _FENCE_RE.match(line):
            if block is not None:
                return "\n".join(block)
            in_fence = not in_fence
            if section_level is not None and in_fence:
                block = []
            continue
        if block is not None:
            block.append(line)
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if not match:
            continue
        level, title = len(match.group(1)), match.group(2)
        if section_level is None:
            if title == wanted:
                section_level = level
        elif level <= section_level:
            break

    if section_level is None:
        raise PromptError(f"Titre « {wanted} » introuvable dans {filename}")
    if block is not None:
        raise PromptError(f"Bloc de code non fermé sous « {wanted} » dans {filename}")
    raise PromptError(f"Aucun bloc de code sous « {wanted} » dans {filename}")


def template_variables(template: str) -> list[str]:
    """Liste les noms des variables {{...}} du template, dans l'ordre, sans doublon."""
    return list(dict.fromkeys(_VARIABLE_RE.findall(template)))


def render(template: str, **variables: object) -> str:
    """Remplace chaque {{variable}} par sa valeur (convertie en texte).

    Lève MissingVariableError si une variable du template n'a pas de valeur. Les variables
    fournies mais absentes du template sont ignorées.
    """
    missing = [name for name in template_variables(template) if name not in variables]
    if missing:
        raise MissingVariableError(missing)
    return _VARIABLE_RE.sub(lambda m: str(variables[m.group(1)]), template)
