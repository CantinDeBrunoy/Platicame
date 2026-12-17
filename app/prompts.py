"""Chargement des prompts depuis prompts/*.md, la source de vérité (on ne les duplique pas).

Exemple :
    template = load_block("04_tutor.md", "Prompt de base")
    texte = render(template, nombre="Léa", nivel="B1.1", ...)
"""

import re
from collections.abc import Iterator
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_VARIABLE_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")
_PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}", re.DOTALL)  # tout motif {{...}}, valide ou non


class PromptError(LookupError):
    """Section ou bloc de code introuvable dans un fichier de prompts."""


class MissingVariableError(KeyError):
    """Une ou plusieurs variables {{...}} du template n'ont pas reçu de valeur."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__(f"Variables non remplies dans le prompt : {', '.join(missing)}")

    def __str__(self) -> str:
        return self.args[0]


def _classify(lines: list[str]) -> Iterator[tuple[str, str, int, str]]:
    """Parcourt le markdown ligne à ligne et classe chaque ligne.

    Renvoie des tuples (type, ligne, niveau, titre) où `type` vaut « open » (ouverture de
    clôture), « close » (fermeture), « code » (ligne à l'intérieur d'une clôture), « heading »
    (titre, avec son niveau et son texte) ou « text ». Les clôtures sont des ``` ou des ~~~
    (au moins 3 caractères). Une clôture se ferme avec le même caractère, au moins aussi long :
    un bloc ouvert par 4 accents graves peut donc contenir des ```.
    """
    fence: tuple[str, int] | None = None
    for line in lines:
        match = _FENCE_RE.match(line)
        if fence is None:
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = (match.group(1)[0], len(match.group(1)))
                yield "open", line, 0, ""
                continue
            heading = _HEADING_RE.match(line)
            if heading:
                yield "heading", line, len(heading.group(1)), heading.group(2)
            else:
                yield "text", line, 0, ""
        elif (
            match
            and match.group(1)[0] == fence[0]
            and len(match.group(1)) >= fence[1]
            and (not match.group(2).strip())
        ):
            fence = None
            yield "close", line, 0, ""
        else:
            yield "code", line, 0, ""


def load_block(filename: str, heading: str, prompts_dir: Path | None = None) -> str:
    """Renvoie le contenu du premier bloc de code (``` ou ~~~) situé sous le titre donné.

    `heading` est le texte du titre, sans les « # » (ex. « `free` — Conversation libre »).
    La recherche s'arrête au titre suivant de même niveau ou de niveau supérieur ; les
    sous-sections sont donc incluses. Les lignes à l'intérieur des blocs de code ne sont
    jamais prises pour des titres. Si le même titre apparaît plusieurs fois au même niveau,
    il est ambigu et PromptError est levée (on ne devine pas lequel l'appelant voulait).
    """
    path = (prompts_dir or PROMPTS_DIR) / filename
    if not path.is_file():
        raise PromptError(f"Fichier de prompts introuvable : {path}")
    items = list(_classify(path.read_text(encoding="utf-8").splitlines()))
    wanted = heading.strip().lstrip("#").strip()

    levels = [level for kind, _, level, title in items if kind == "heading" and title == wanted]
    for level in set(levels):
        if levels.count(level) > 1:
            raise PromptError(
                f"Titre « {wanted} » ambigu dans {filename} : il apparaît "
                f"{levels.count(level)} fois au niveau {level}"
            )

    section_level: int | None = None  # niveau du titre trouvé, None tant qu'on ne l'a pas
    block: list[str] | None = None  # lignes du bloc en cours de lecture

    for kind, line, level, title in items:
        if block is not None:
            if kind == "close":
                return "\n".join(block)
            block.append(line)
        elif kind == "open":
            if section_level is not None:
                block = []
        elif kind == "heading":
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

    Lève MissingVariableError si une variable du template n'a pas de valeur, ou si le template
    contient un motif {{...}} qui n'est pas une variable valide ({{}}, {{ a b }}, {{a-b}}…) :
    un tel motif finirait sinon tel quel dans le prompt envoyé au modèle. Les accolades simples
    (JSON d'exemple) restent intactes, et les variables fournies mais absentes du template sont
    ignorées. Les valeurs insérées ne sont jamais réinterprétées.
    """
    problems: list[str] = []

    def substitute(match: re.Match[str]) -> str:
        valid = _VARIABLE_RE.fullmatch(match.group(0))
        label = valid.group(1) if valid else match.group(0)
        if valid and label in variables:
            return str(variables[label])
        if label not in problems:
            problems.append(label)
        return match.group(0)

    text = _PLACEHOLDER_RE.sub(substitute, template)
    if problems:
        raise MissingVariableError(problems)
    return text
