"""Serveur vocal autonome (sans le reste de l'API) : pour la page de test et les mesures.

Lancement : python scripts/run_voice.py
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.voice.router import router, shutdown_calls


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield
    await shutdown_calls()


def create_voice_app() -> FastAPI:
    """Application FastAPI minimale : le routeur vocal et une redirection vers la page de test."""
    app = FastAPI(title="Platícame — voix", lifespan=_lifespan)
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse("/voice/test")

    return app
