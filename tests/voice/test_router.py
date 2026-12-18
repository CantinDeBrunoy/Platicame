"""Tests du routeur vocal et de l'observateur Pipecat (sans GPU : aucun modèle chargé)."""

from types import SimpleNamespace

import pytest

pytest.importorskip("pipecat", reason="groupe de dépendances `voice` non installé")

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pipecat.frames.frames import (  # noqa: E402
    BotStartedSpeakingFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection  # noqa: E402

from app.shared.types import LatencyEvent, StateEvent, TranscriptEvent  # noqa: E402
from app.voice.events import UserUtterance  # noqa: E402
from app.voice.pipeline import CallSession, LiveEventObserver  # noqa: E402
from app.voice.router import session_from_request_data  # noqa: E402
from app.voice.server import create_voice_app  # noqa: E402


def test_session_defaults() -> None:
    session = session_from_request_data(None)
    assert session.config.level == "B1.1"
    assert "MODO: CONVERSACIÓN LIBRE." in session.config.system_prompt
    assert session.session_id


def test_session_from_request_data() -> None:
    session = session_from_request_data({"level": "A2.1", "name": "Léa", "sessionId": "s-1"})
    assert session.session_id == "s-1"
    assert session.config.patience.max_silence_secs == pytest.approx(1.5)
    assert "Léa" in session.config.system_prompt


@pytest.mark.parametrize(
    "data",
    [
        {"level": "Z9"},
        {"mode": "exam"},
        {"mode": "debate"},  # debate sans `tema`
        # Relecture : `extra`, `name` et `topic` sont validés et bornés.
        {"extra": "pas un dict"},
        {"extra": {"tema": "x" * 301}},
        {"extra": {f"k_{chr(97 + i % 26)}{'a' * (i // 26)}": "v" for i in range(21)}},
        {"extra": {"Mauvaise clé!": "v"}},
        {"extra": {"nombre": "Autre"}},
        {"name": "x" * 61},
        {"topic": "x" * 201},
    ],
)
def test_session_rejects_bad_request_data(data: dict) -> None:
    with pytest.raises(HTTPException) as exc:
        session_from_request_data(data)
    assert exc.value.status_code == 422


def test_test_page_is_served() -> None:
    client = TestClient(create_voice_app())
    page = client.get("/voice/test")
    assert page.status_code == 200
    assert "/api/offer" in page.text and "client-ready" in page.text
    assert client.get("/", follow_redirects=False).status_code in (302, 307)


def test_offer_rejects_malformed_body() -> None:
    client = TestClient(create_voice_app())
    assert client.post("/api/offer", json={"foo": 1}).status_code == 422


async def test_observer_turns_frames_into_live_events() -> None:
    session = session_from_request_data({"level": "C1.1"})
    observer = LiveEventObserver(session)

    async def push(frame, direction=FrameDirection.DOWNSTREAM) -> None:
        await observer.on_push_frame(SimpleNamespace(frame=frame, direction=direction))

    await push(VADUserStartedSpeakingFrame())
    await push(VADUserStoppedSpeakingFrame(stop_secs=0.2))
    await push(TranscriptionFrame("Hola profe", "u", "2026-12-17T00:00:00Z"))
    events, _ = session.tracker.user_turn_ended(session.tracker._vad_stopped_at or 0.0)
    session.publish(events)
    await push(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)  # ignorée : doublon
    await push(BotStartedSpeakingFrame())

    received = []
    while not session.events.empty():
        received.append(session.events.get_nowait())
    assert StateEvent(value="listening") in received
    assert StateEvent(value="thinking") in received
    assert received.count(StateEvent(value="speaking")) == 1
    assert TranscriptEvent(speaker="user", text="Hola profe", final=False, turn_index=0) in received
    assert sum(isinstance(e, LatencyEvent) for e in received) == 1


async def test_utterance_hooks_run_in_background_and_errors_are_contained() -> None:
    seen: list[UserUtterance] = []

    async def corrector(utterance: UserUtterance) -> None:
        seen.append(utterance)

    async def broken(utterance: UserUtterance) -> None:
        raise RuntimeError("boum")

    session = session_from_request_data(None)
    session.utterance_hooks[:] = [corrector, broken]
    session.dispatch_utterance(UserUtterance(text="Yo soy cansado", turn_index=1, context=""))
    session.dispatch_utterance(None)
    for task in list(session._hook_tasks):
        await task
    assert [u.text for u in seen] == ["Yo soy cansado"]


def test_call_session_is_isolated_from_module_hooks() -> None:
    a = session_from_request_data(None)
    b = session_from_request_data(None)
    a.utterance_hooks.append(lambda u: None)
    assert b.utterance_hooks == []
    assert isinstance(a, CallSession)


def test_session_passes_name_and_topic_to_whisper_prompt() -> None:
    session = session_from_request_data({"name": "Léa", "topic": "viajes"})
    assert (session.config.student_name, session.config.topic) == ("Léa", "viajes")


async def test_failed_call_setup_closes_the_connection(monkeypatch) -> None:
    # Relecture : si le pipeline ne se monte pas, la connexion restait enregistrée et
    # chaque offre suivante recevait une erreur 400.
    from app.voice import pipeline

    def broken(connection, session):
        raise FileNotFoundError("Kokoro absent")

    closed: list[bool] = []

    async def disconnect() -> None:
        closed.append(True)

    monkeypatch.setattr(pipeline, "build_call_task", broken)
    await pipeline.run_call(SimpleNamespace(disconnect=disconnect), session_from_request_data({}))
    assert closed == [True]
