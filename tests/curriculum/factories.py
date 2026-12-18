"""Petit programme synthétique pour tester le moteur sans dépendre des vraies données."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.curriculum.models import (
    Character,
    Curriculum,
    Mission,
    Roleplay,
    SubLevelFile,
    Unit,
    VocabEntry,
)
from app.curriculum.planner import CallPlan, plan_next_call, record_call
from app.curriculum.state import LearnerState

START = datetime(2027, 1, 4, 18, 0, tzinfo=UTC)

CHARACTER = Character(
    name="Lupita",
    accent="chilango (Ciudad de México)",
    personality_fr="Voisine bavarde.",
    description_es="vecina del alumno",
    caracter_es="platicadora y servicial",
    voice="es-MX-female-1",
)


def make_vocab(prefix: str, n: int = 24, core: int = 8) -> list[VocabEntry]:
    return [
        VocabEntry(
            es=f"{prefix} palabra {i}",
            fr=f"{prefix} mot {i}",
            core=i < core,
            example=f"Uso {prefix} palabra {i}." if i < core else None,
        )
        for i in range(n)
    ]


def make_roleplay(rp_id: str, words: list[str], *, mission: bool = False) -> Roleplay:
    fields = dict(
        id=rp_id,
        title_fr=f"Jeu {rp_id}",
        country="Mexique",
        city="Ciudad de México",
        duration_min=12 if mission else 8,
        description_fr="Description.",
        character=CHARACTER,
        situation_es="Situación sencilla.",
        goal_es="Conseguir algo.",
        complications_es="Una complicación.",
        target_words=words[:5],
    )
    if mission:
        return Mission(**fields, objectives_es=["Saludar", "Pedir algo", "Despedirse"])
    return Roleplay(**fields)


def make_unit(
    unit_id: str, sub_level: str, prerequisites: list[str], *, project: bool = False
) -> Unit:
    vocab = [] if project else make_vocab(unit_id)
    # Un projet n'a pas de vocabulaire propre : ses mots visés viennent de ses unités.
    words = [v.es for v in vocab] or [f"{prerequisites[0]} palabra {i}" for i in range(5)]
    label = "escena" if project else "rp"
    return Unit(
        id=unit_id,
        code=unit_id.upper(),
        kind="project" if project else "unit",
        sub_level=sub_level,
        title_fr=f"Unité {unit_id}",
        title_es=f"Unidad {unit_id}",
        can_do_fr="Je sais faire.",
        theme_es=f"tema de {unit_id}",
        grammar_fr=["ser"],
        structures_es="ser, estar",
        prerequisites=prerequisites,
        vocabulary=vocab,
        roleplays=[make_roleplay(f"{unit_id}-{label}{i}", words) for i in (1, 2, 3)],
        mission=make_roleplay(f"{unit_id}-mision", words, mission=True),
    )


def small_curriculum() -> Curriculum:
    """A1.1 : u1, u2 (u1), u3 (u1), p1 (projet : u1, u2, u3) ; A2.1 : u4 (u2)."""
    return Curriculum(
        sub_levels=[
            SubLevelFile(
                sub_level="A1.1",
                title_fr="Débuts",
                units=[
                    make_unit("u1", "A1.1", []),
                    make_unit("u2", "A1.1", ["u1"]),
                    make_unit("u3", "A1.1", ["u1"]),
                    make_unit("p1", "A1.1", ["u1", "u2", "u3"], project=True),
                ],
            ),
            SubLevelFile(
                sub_level="A2.1",
                title_fr="Suite",
                units=[make_unit("u4", "A2.1", ["u2"])],
            ),
        ]
    )


Grader = Callable[[int, CallPlan], float]


def simulate(
    curriculum: Curriculum,
    grader: Grader,
    calls: int,
    *,
    state: LearnerState | None = None,
    start: datetime = START,
    step: timedelta = timedelta(days=1),
) -> tuple[list[CallPlan], LearnerState]:
    """Enchaîne `calls` appels proposés par le programme, notés par `grader`."""
    state = state or LearnerState()
    plans: list[CallPlan] = []
    now = start
    for index in range(calls):
        plan = plan_next_call(state, now, curriculum=curriculum)
        plans.append(plan)
        grade = grader(index, plan)
        state = record_call(
            state, plan, grade, now, mission_done=True, curriculum=curriculum
        ).state
        now += step
    return plans, state
