"""Routeur FastAPI de la voix : négociation WebRTC (POST /api/offer) et page de test.

À l'intégration, le manager monte ce routeur dans app/api/main.py :
    from app.voice.router import router as voice_router
    app.include_router(voice_router)

Le client (SDK Pipecat ou page de test) envoie l'offre SDP ; les paramètres de l'appel
passent dans `requestData` : `{"level": "B1.1", "mode": "free", "name": "Cantin",
"sessionId": "..."}` (tous facultatifs).
"""

import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from loguru import logger
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    ConnectionMode,
    IceCandidate,
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from app.prompts import MissingVariableError
from app.voice.config import build_call_config, parse_level
from app.voice.events import UtteranceHook
from app.voice.pipeline import CallSession, run_call
from app.voice.tutor_prompt import MODE_HEADINGS, TutorProfile, build_tutor_prompt

STATIC_DIR = Path(__file__).resolve().parent / "static"

router = APIRouter()
# Un seul appel à la fois : une seule carte graphique, un seul élève.
_handler = SmallWebRTCRequestHandler(connection_mode=ConnectionMode.SINGLE)

# Points d'accroche appliqués à chaque nouvel appel (le correcteur s'y inscrira en T09).
utterance_hooks: list[UtteranceHook] = []


_ExtraKey = Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,40}$")]
_ExtraValue = Annotated[str, StringConstraints(max_length=300)]
# Variables du profil que `extra` ne doit pas écraser (elles ont leurs propres champs).
_RESERVED_EXTRA = {"nombre", "nivel"}


class CallRequestData(BaseModel):
    """`requestData` envoyé par le client avec l'offre WebRTC (tout est facultatif)."""

    model_config = ConfigDict(extra="ignore")

    level: str | None = Field(None, max_length=10)
    mode: str | None = Field(None, max_length=20)
    name: str | None = Field(None, max_length=60)
    topic: str | None = Field(None, max_length=200)
    sessionId: str | None = Field(None, max_length=100)  # noqa: N815 (nom du client)
    extra: dict[_ExtraKey, _ExtraValue] = Field(default_factory=dict, max_length=20)


def session_from_request_data(data: dict[str, Any] | None) -> CallSession:
    """Construit la session d'appel à partir du `requestData` du client."""
    try:
        request = CallRequestData.model_validate(data or {})
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"requestData invalide : {exc}") from exc
    if reserved := _RESERVED_EXTRA & request.extra.keys():
        raise HTTPException(status_code=422, detail=f"Clés réservées dans extra : {reserved}")
    data = request.model_dump(exclude_none=True)
    level = str(data.get("level") or "B1.1")
    mode = str(data.get("mode") or "free")
    try:
        parse_level(level)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if mode not in MODE_HEADINGS:
        raise HTTPException(status_code=422, detail=f"Mode inconnu : {mode}")
    profile = TutorProfile(nivel=level, extra=dict(data.get("extra") or {}))
    if data.get("name"):
        profile.nombre = str(data["name"])
    try:
        prompt = build_tutor_prompt(profile, mode)
    except MissingVariableError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    topic = data.get("topic") or profile.extra.get("tema") or None
    return CallSession(
        build_call_config(
            level,
            prompt,
            student_name=profile.nombre,
            topic=str(topic) if topic else None,
        ),
        session_id=str(data.get("sessionId") or uuid.uuid4()),
        utterance_hooks=utterance_hooks,
    )


@router.post("/api/offer")
async def offer(body: dict[str, Any], background_tasks: BackgroundTasks) -> dict[str, Any]:
    """Négociation WebRTC : reçoit l'offre SDP, lance l'appel, renvoie la réponse SDP."""
    try:
        request = SmallWebRTCRequest.from_dict(body)
    except (TypeError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=f"Offre invalide : {exc}") from exc
    session = session_from_request_data(request.request_data)

    async def on_connection(connection: SmallWebRTCConnection) -> None:
        logger.info(f"Nouvel appel {session.session_id} (niveau {session.config.level})")
        background_tasks.add_task(run_call, connection, session)

    answer = await _handler.handle_web_request(request, on_connection)
    if answer is None:
        raise HTTPException(status_code=500, detail="Pas de réponse SDP")
    return answer


@router.patch("/api/offer")
async def offer_ice_candidates(body: dict[str, Any]) -> dict[str, str]:
    """Candidats ICE envoyés après l'offre (« trickle ICE » du SDK Pipecat)."""
    try:
        request = SmallWebRTCPatchRequest(
            pc_id=body["pc_id"],
            candidates=[_ice_candidate(c) for c in body.get("candidates", [])],
        )
    except (KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Requête invalide : {exc}") from exc
    await _handler.handle_patch_request(request)
    return {"status": "success"}


def _ice_candidate(raw: dict[str, Any]) -> IceCandidate:
    return IceCandidate(
        candidate=raw.get("candidate", ""),
        sdp_mid=raw.get("sdp_mid", raw.get("sdpMid", "")),
        sdp_mline_index=raw.get("sdp_mline_index", raw.get("sdpMLineIndex", 0)),
    )


@router.get("/voice/test", include_in_schema=False)
async def test_page() -> FileResponse:
    """Page de test de l'appel (bouton appeler/raccrocher, sous-titres, état, latence)."""
    return FileResponse(STATIC_DIR / "index.html")


async def shutdown_calls() -> None:
    """Ferme les connexions WebRTC ouvertes (à appeler à l'arrêt du serveur)."""
    await _handler.close()
