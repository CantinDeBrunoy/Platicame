"""Paramètres, voix et modèles disponibles."""

import httpx
from fastapi import APIRouter

from app.api.deps import DbDep, OllamaTransportDep, SettingsDep
from app.db import repository as repo
from app.db.models import AppSettings, AppSettingsUpdate, ModelInfo, Voice

router = APIRouter(prefix="/api", tags=["paramètres"])

# Liste PROVISOIRE (TODO T05 : remplacer par les voix réellement installées, Kokoro ou Piper).
VOICES: list[Voice] = [
    Voice(id="es-MX-female-1", name="Lupita", accent="mexico", gender="female", engine="kokoro"),
    Voice(id="es-MX-male-1", name="Diego", accent="mexico", gender="male", engine="kokoro"),
    Voice(id="es-CO-female-1", name="Catalina", accent="colombia", gender="female",
          engine="piper"),
    Voice(id="es-CO-male-1", name="Andrés", accent="colombia", gender="male", engine="piper"),
    Voice(id="es-AR-female-1", name="Valeria", accent="argentina", gender="female",
          engine="piper"),
    Voice(id="es-CL-female-1", name="Francisca", accent="chile", gender="female",
          engine="piper"),
    Voice(id="es-PE-female-1", name="Rosa", accent="peru", gender="female", engine="piper"),
    Voice(id="es-PE-male-1", name="Wilmer", accent="peru", gender="male", engine="piper"),
    Voice(id="es-LA-neutral-1", name="Sofía", accent="neutral", gender="female",
          engine="kokoro"),
]

OLLAMA_TAGS_TIMEOUT_S = 3.0


@router.get("/settings", response_model=AppSettings)
def read_settings(db: DbDep) -> AppSettings:
    """Paramètres de l'application (valeurs par défaut pour ce qui n'a jamais été réglé)."""
    return repo.get_app_settings(db)


@router.put("/settings", response_model=AppSettings)
def put_settings(body: AppSettingsUpdate, db: DbDep) -> AppSettings:
    """Met à jour les paramètres. Seuls les champs envoyés changent."""
    return repo.update_settings(db, body)


@router.get("/voices", response_model=list[Voice])
def read_voices() -> list[Voice]:
    """Voix du prof proposées (liste statique provisoire)."""
    return VOICES


@router.get("/models", response_model=list[ModelInfo])
async def read_models(settings: SettingsDep, transport: OllamaTransportDep) -> list[ModelInfo]:
    """Modèles installés dans Ollama (/api/tags). Liste vide si Ollama ne répond pas."""
    try:
        async with httpx.AsyncClient(
            base_url=settings.ollama_url, timeout=OLLAMA_TAGS_TIMEOUT_S, transport=transport
        ) as client:
            response = await client.get("/api/tags")
            response.raise_for_status()
            payload = response.json()
        models = []
        for item in payload.get("models", []):
            details = item.get("details") or {}
            models.append(
                ModelInfo(
                    name=item["name"],
                    size_bytes=item.get("size"),
                    parameter_size=details.get("parameter_size"),
                    family=details.get("family"),
                )
            )
        return models
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        # Ollama absent, lent ou réponse inattendue : liste vide plutôt qu'une erreur 500.
        return []
