"""Raccord avec le contrat d'API existant, sans le changer (branchement prévu en T09).

- `skills_tree` : les unités et projets deviennent les `SkillNode` de GET /api/skills-tree.
- `scenarios` : les jeux de rôle des unités jouables deviennent des `Scenario`
  (GET /api/scenarios), en plus des scénarios du catalogue qu'ils reprennent.
"""

from app.curriculum.models import Curriculum, Roleplay, Unit
from app.curriculum.planner import CEFR_ORDER, is_open, level_open, unit_mastery
from app.curriculum.state import LearnerState
from app.db.models import Character, Scenario, SkillNode, SkillNodeState, SkillsTreeLevel


def unit_state(curriculum: Curriculum, state: LearnerState, unit: Unit) -> SkillNodeState:
    """`validated` (mission réussie ou acquise), `in_progress` (ouverte), sinon `locked`."""
    if state.is_validated(unit.id):
        return "validated"
    return "in_progress" if is_open(curriculum, state, unit) else "locked"


def skills_tree(curriculum: Curriculum, state: LearnerState) -> list[SkillsTreeLevel]:
    """Parcours A1 → C2 : une unité ou un projet par nœud, rangé sous son niveau CECR."""
    levels: dict[str, list[SkillNode]] = {level: [] for level in CEFR_ORDER}
    for unit in curriculum.units:
        levels[unit.cefr].append(
            SkillNode(
                id=unit.id,
                title=f"{unit.code} · {unit.title_fr}",
                description_fr=unit.can_do_fr,
                structures=unit.structures_es,
                state=unit_state(curriculum, state, unit),
                mastery=unit_mastery(curriculum, state, unit.id),
            )
        )
    return [SkillsTreeLevel(level=level, skills=nodes) for level, nodes in levels.items()]


def roleplay_scenario(unit: Unit, roleplay: Roleplay) -> Scenario:
    """Un jeu de rôle d'unité au format `Scenario` de l'API."""
    character = roleplay.character
    return Scenario(
        id=roleplay.id,
        title=roleplay.title_fr,
        country=roleplay.country,
        city=roleplay.city,
        min_level=unit.cefr,
        duration_min=roleplay.duration_min,
        description_fr=roleplay.description_fr,
        character=Character(
            name=character.name,
            accent=character.accent,
            personality_fr=character.personality_fr,
            description_es=character.description_es,
            caracter_es=character.caracter_es,
            voice=character.voice,
        ),
        situation_es=roleplay.situation_es,
        goal_es=roleplay.goal_es,
        complications_es=roleplay.complications_es,
    )


def scenarios(curriculum: Curriculum, state: LearnerState) -> list[Scenario]:
    """Jeux de rôle (sans les missions) des unités ouvertes ou validées, dans l'ordre du
    programme. Ceux qui reprennent un scénario du catalogue (`scenario_id`) sont omis : le
    catalogue les sert déjà."""
    result: list[Scenario] = []
    for unit in curriculum.units:
        playable = state.is_validated(unit.id) or is_open(curriculum, state, unit)
        if not playable or not level_open(unit, state.cefr_level):
            continue
        result.extend(
            roleplay_scenario(unit, rp) for rp in unit.roleplays if rp.scenario_id is None
        )
    return result
