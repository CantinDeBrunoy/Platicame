"""Vérifie les données du programme et simule les prochains appels de deux élèves.

    python scripts/curriculum_check.py [--calls 10]

1. Valide `data/curriculum/` (mêmes règles que `load_curriculum`) et affiche un résumé.
2. Simule, à raison d'un appel par jour, les appels d'un élève A1.1 qui a de bonnes notes,
   puis d'un élève qui a de mauvaises notes. Aucune base, aucun modèle : seulement
   `plan_next_call` et `record_call`.
"""

import argparse
import io
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.curriculum import (  # noqa: E402
    CallPlan,
    CurriculumError,
    LearnerState,
    load_curriculum,
    plan_next_call,
    record_call,
)
from app.curriculum.models import Curriculum  # noqa: E402

START = datetime(2027, 1, 4, 18, 0, tzinfo=UTC)

GOOD = [16, 15, 17, 16, 15, 16, 17, 15, 16, 16]
WEAK = [9, 8, 8, 9, 11, 13, 12, 9, 10, 11]


def summary(curriculum: Curriculum) -> None:
    units = [u for u in curriculum.units if u.kind == "unit"]
    projects = [u for u in curriculum.units if u.kind == "project"]
    roleplays = sum(len(u.roleplays) for u in curriculum.units)
    words = sum(len(u.vocabulary) for u in units)
    print(
        f"Données valides : {len(curriculum.sub_levels)} sous-niveaux, {len(units)} unités, "
        f"{len(projects)} projets, {roleplays} jeux de rôle ou scènes, "
        f"{len(curriculum.units)} missions, {words} mots."
    )
    for block in curriculum.sub_levels:
        codes = " · ".join(f"{u.code} {u.title_fr}" for u in block.units)
        print(f"  {block.sub_level} {block.title_fr} : {codes}")


def describe(plan: CallPlan) -> str:
    what = f"{plan.unit_code} {plan.step_fr}"
    if plan.roleplay is not None:
        rp = plan.roleplay
        what += f" — {rp.character.name}, {rp.city} ({rp.title_fr})"
    else:
        what += f" — {plan.unit_title_fr}"
    return what


def simulate(curriculum: Curriculum, title: str, grades: Callable[[int], float], calls: int):
    print(f"\n{title}")
    state = LearnerState()
    now = START
    for index in range(calls):
        plan = plan_next_call(state, now, curriculum=curriculum)
        grade = grades(index)
        update = record_call(state, plan, grade, now, mission_done=True, curriculum=curriculum)
        state = update.state
        marker = "  ✔ unité validée" if update.unit_validated else ""
        print(
            f"{index + 1:>3}. {now:%d/%m} [{plan.kind:<11}] {describe(plan)}"
            f"  → {grade:g}/20{marker}"
        )
        print(f"      pourquoi : {plan.reason_fr}")
        print(f"      vocabulaire visé : {plan.vocabulario}")
        now += timedelta(days=1)


def main() -> int:
    # Sortie en UTF-8 même redirigée vers un fichier sous Windows (sinon cp1252 : « → »,
    # « ✔ » et les guillemets font planter print).
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--calls", type=int, default=10)
    args = parser.parse_args()
    try:
        curriculum = load_curriculum()
    except CurriculumError as error:
        print(error)
        return 1
    summary(curriculum)
    simulate(
        curriculum,
        "Élève A1.1 avec de bonnes notes :",
        lambda i: GOOD[i % len(GOOD)],
        args.calls,
    )
    simulate(
        curriculum,
        "Élève A1.1 avec de mauvaises notes :",
        lambda i: WEAK[i % len(WEAK)],
        args.calls,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
