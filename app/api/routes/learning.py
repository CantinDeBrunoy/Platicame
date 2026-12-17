"""Parcours de compétences, révisions et scénarios."""

import json
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import DbDep, SchedulerDep
from app.db import repository as repo
from app.db.models import (
    ReviewAnswerRequest,
    ReviewAnswerResponse,
    ReviewItem,
    Scenario,
    SkillsTreeLevel,
)

router = APIRouter(prefix="/api", tags=["apprentissage"])


@router.get("/skills-tree", response_model=list[SkillsTreeLevel])
def read_skills_tree(db: DbDep) -> list[SkillsTreeLevel]:
    """Parcours : niveaux A1 → C2 et leurs compétences (état, maîtrise 0..1)."""
    return repo.get_skills_tree(db)


@router.get("/reviews/due", response_model=list[ReviewItem])
def read_due_reviews(
    db: DbDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[ReviewItem]:
    """Éléments à réviser (erreurs récurrentes et vocabulaire) dont l'échéance est passée."""
    return repo.list_due_reviews(db, limit=limit)


@router.post("/reviews/{review_id}/answer", response_model=ReviewAnswerResponse)
def answer_review(
    review_id: str, body: ReviewAnswerRequest, db: DbDep, scheduler: SchedulerDep
) -> ReviewAnswerResponse:
    """Enregistre « je savais / je ne savais pas » et replanifie la carte."""
    row = repo.get_review(db, review_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Révision inconnue.")
    now = repo.utcnow()
    schedule = scheduler(json.loads(row["card_state"]), body.knew, now)
    repo.record_review_answer(
        db,
        review_id,
        body.knew,
        next_due_at=schedule.next_due_at,
        card_state=schedule.card_state,
        now=now,
    )
    return ReviewAnswerResponse(
        id=review_id, knew=body.knew, next_due_at=repo.to_iso(schedule.next_due_at)
    )


@router.get("/scenarios", response_model=list[Scenario])
def read_scenarios(db: DbDep) -> list[Scenario]:
    """Jeux de rôle situés en Amérique latine, avec leur personnage."""
    return repo.list_scenarios(db)
