"""Application FastAPI de Platícame : routes REST du contrat d'API (prompts/01_gpt_interface.md).

Lancement : uvicorn app.api.main:app --reload
La base SQLite (Settings.db_path) est créée au démarrage si elle n'existe pas.
POST /api/offer (négociation WebRTC) est ajouté par T05.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import learning, profile, sessions, settings
from app.config import get_settings
from app.db.connection import initialize


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crée (ou met à jour) la base une fois au démarrage, avec les réglages éventuellement
    remplacés. Les requêtes ne font ensuite qu'ouvrir une connexion."""
    settings_factory = app.dependency_overrides.get(get_settings, get_settings)
    initialize(settings_factory().db_path)
    yield


app = FastAPI(title="Platícame", version="0.1.0", lifespan=lifespan)

for module in (profile, sessions, learning, settings):
    app.include_router(module.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    """Indique que le backend répond."""
    return {"status": "ok"}
