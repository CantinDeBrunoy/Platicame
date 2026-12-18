"""Profil et onboarding."""

from fastapi import APIRouter

from app.api.deps import DbDep
from app.db import repository as repo
from app.db.models import OnboardingRequest, OnboardingResponse
from app.shared.types import Profile

router = APIRouter(prefix="/api/profile", tags=["profil"])


@router.get("", response_model=Profile)
def read_profile(db: DbDep) -> Profile:
    """Profil de l'apprenant (valeurs dérivées provisoires, voir TODO T04 dans le dépôt)."""
    return repo.build_profile(db)


@router.put("/onboarding", response_model=OnboardingResponse)
def put_onboarding(body: OnboardingRequest, db: DbDep) -> OnboardingResponse:
    """Enregistre prénom, accent, voix, objectif et temps visé par jour."""
    return repo.save_onboarding(db, body)
