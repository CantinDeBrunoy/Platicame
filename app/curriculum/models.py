"""Modèles des données du programme (`data/curriculum/*.json`).

Un fichier par sous-niveau (A1.1 … B2.2). Chaque fichier contient 4 unités puis un projet.
L'ordre des fichiers et des unités dans les fichiers est l'ordre du programme.

Les textes en espagnol (`*_es`, `vocabulary[].es`, `objectives_es`…) sont injectés dans le
prompt du tuteur : espagnol d'Amérique latine uniquement (vérifié par `validation.py`).
"""

from functools import cached_property
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.types import SUB_LEVEL_PATTERN, CefrLevel

UnitKind = Literal["unit", "project"]

ID_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class DataModel(BaseModel):
    """Base des données du programme : champs inconnus refusés, objets figés."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class VocabEntry(DataModel):
    """Un mot ou une expression de l'unité, avec sa traduction.

    `core` : mot essentiel ; il devient une carte de révision FSRS après la leçon, et il
    lui faut alors un exemple.
    """

    es: str = Field(min_length=1)
    fr: str = Field(min_length=1)
    core: bool = False
    example: str | None = None


class Character(DataModel):
    """Personnage d'un jeu de rôle (mêmes champs que `Character` de l'API, plus `voseo`)."""

    name: str
    accent: str  # ex. « chilango (Ciudad de México) »
    personality_fr: str
    description_es: str  # {{descripcion_personaje}}
    caracter_es: str  # {{caracter}}
    voice: str  # id de voix (GET /api/voices)
    voseo: bool = False  # le personnage dit « vos » (seulement à partir de A2.2)


class Roleplay(DataModel):
    """Jeu de rôle (ou scène d'un projet), au format du bloc personnage du tuteur."""

    id: str = Field(pattern=ID_PATTERN)
    title_fr: str
    country: str
    city: str
    duration_min: int = Field(ge=5, le=20)
    description_fr: str
    scenario_id: str | None = None  # scénario existant (app/db/catalog.py) repris tel quel
    character: Character
    situation_es: str  # {{situacion}}
    goal_es: str  # {{meta_alumno}}
    complications_es: str  # {{complicaciones}}
    target_words: list[str] = Field(min_length=4, max_length=10)  # vocabulaire visé


class Mission(Roleplay):
    """Mission de fin d'unité ou de projet : un jeu de rôle plus long, avec des objectifs."""

    objectives_es: list[str] = Field(min_length=3, max_length=6)


class Unit(DataModel):
    """Unité du programme (`kind="unit"`) ou projet (`kind="project"`).

    Pour un projet, `roleplays` sont les 3 scènes, jouées dans l'ordre, et le vocabulaire
    est celui des unités qu'il assemble (liste vide permise).
    """

    id: str = Field(pattern=ID_PATTERN)
    code: str  # « U01 », « P-A1.1 »
    kind: UnitKind
    sub_level: str = Field(pattern=SUB_LEVEL_PATTERN)
    title_fr: str
    title_es: str
    can_do_fr: str  # « Je sais… »
    theme_es: str  # {{tema}}
    grammar_fr: list[str] = Field(min_length=1)
    structures_es: str  # {{estructuras}}
    prerequisites: list[str] = Field(default_factory=list)
    vocabulary: list[VocabEntry] = Field(default_factory=list)
    roleplays: list[Roleplay] = Field(min_length=3)
    mission: Mission

    @property
    def cefr(self) -> CefrLevel:
        return self.sub_level.split(".")[0]  # type: ignore[return-value]

    @property
    def core_vocabulary(self) -> list[VocabEntry]:
        return [entry for entry in self.vocabulary if entry.core]

    def roleplay(self, roleplay_id: str) -> Roleplay | None:
        if self.mission.id == roleplay_id:
            return self.mission
        return next((rp for rp in self.roleplays if rp.id == roleplay_id), None)


class SubLevelFile(DataModel):
    """Contenu d'un fichier `data/curriculum/<sous-niveau>.json`."""

    sub_level: str = Field(pattern=SUB_LEVEL_PATTERN)
    title_fr: str
    units: list[Unit] = Field(min_length=1)


class Curriculum(DataModel):
    """Le programme entier, dans l'ordre."""

    sub_levels: list[SubLevelFile]

    @cached_property
    def units(self) -> list[Unit]:
        return [unit for block in self.sub_levels for unit in block.units]

    @cached_property
    def by_id(self) -> dict[str, Unit]:
        return {unit.id: unit for unit in self.units}

    @cached_property
    def order(self) -> dict[str, int]:
        return {unit.id: index for index, unit in enumerate(self.units)}

    def unit(self, unit_id: str) -> Unit:
        try:
            return self.by_id[unit_id]
        except KeyError:
            raise KeyError(f"unité inconnue : {unit_id}") from None

    def unit_of_roleplay(self, roleplay_id: str) -> Unit | None:
        for unit in self.units:
            if unit.roleplay(roleplay_id) is not None:
                return unit
        return None

    def prerequisite_closure(self, unit_id: str) -> set[str]:
        """Tous les prérequis, directs ou non, d'une unité (sans l'unité elle-même)."""
        seen: set[str] = set()
        stack = list(self.unit(unit_id).prerequisites)
        while stack:
            current = stack.pop()
            if current in seen or current not in self.by_id:
                continue
            seen.add(current)
            stack.extend(self.by_id[current].prerequisites)
        return seen
