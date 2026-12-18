"""Dépendances FastAPI : réglages, connexion à la base, transport HTTP vers Ollama, planificateur
de révisions. Les tests les remplacent avec `app.dependency_overrides`."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Any, Protocol

import httpx
from fastapi import Depends

from app.config import Settings, get_settings
from app.db.connection import connect


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> Iterator[sqlite3.Connection]:
    """Connexion à la base pour la durée d'une requête. Les migrations ont déjà été faites au
    démarrage (ou à la première ouverture dans ce processus) : rien n'est relancé ici."""
    conn = connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def get_ollama_transport() -> httpx.AsyncBaseTransport | None:
    """Transport httpx vers Ollama (None = réseau réel). Remplacé par un faux en test."""
    return None


SettingsDep = Annotated[Settings, Depends(get_settings)]
DbDep = Annotated[sqlite3.Connection, Depends(get_db)]
OllamaTransportDep = Annotated[httpx.AsyncBaseTransport | None, Depends(get_ollama_transport)]


# ---------------------------------------------------------------------------
# Révisions : point de branchement pour T06
# ---------------------------------------------------------------------------


@dataclass
class ReviewSchedule:
    """Résultat d'un planificateur : prochaine échéance et nouvel état de la carte."""

    next_due_at: datetime
    card_state: dict[str, Any]


class ReviewScheduler(Protocol):
    """Calcule la prochaine échéance d'une carte après une réponse."""

    def __call__(self, card_state: dict[str, Any], knew: bool, now: datetime) -> ReviewSchedule:
        ...


def naive_scheduler(card_state: dict[str, Any], knew: bool, now: datetime) -> ReviewSchedule:
    """Planificateur PROVISOIRE (TODO T06 : remplacer par la vraie répétition espacée).

    Su : intervalle doublé (1 jour minimum). Pas su : la carte revient dans 10 minutes.
    """
    state = dict(card_state)
    state["reps"] = int(state.get("reps", 0)) + 1
    if knew:
        interval = max(1.0, float(state.get("interval_days", 0)) * 2)
        state["interval_days"] = interval
        return ReviewSchedule(now + timedelta(days=interval), state)
    state["lapses"] = int(state.get("lapses", 0)) + 1
    state["interval_days"] = 0
    return ReviewSchedule(now + timedelta(minutes=10), state)


def get_review_scheduler() -> ReviewScheduler:
    """Planificateur utilisé par POST /api/reviews/:id/answer."""
    return naive_scheduler


SchedulerDep = Annotated[ReviewScheduler, Depends(get_review_scheduler)]
