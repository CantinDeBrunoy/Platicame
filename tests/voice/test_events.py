"""Tests de la conversion de l'appel en LiveEvent (machine à états pure)."""

from app.shared.types import LatencyEvent, LiveEventAdapter, StateEvent, TranscriptEvent
from app.voice.events import WAITING_DISPLAY_DELAY_S, CallEventTracker, to_wire


def states(events) -> list[str]:
    return [e.value for e in events if isinstance(e, StateEvent)]


def test_to_wire_uses_contract_keys() -> None:
    wire = to_wire(TranscriptEvent(speaker="user", text="hola", final=True, turn_index=3))
    assert wire == {
        "type": "transcript",
        "speaker": "user",
        "text": "hola",
        "final": True,
        "turnIndex": 3,
    }
    assert LiveEventAdapter.validate_python(wire) == TranscriptEvent(
        speaker="user", text="hola", final=True, turn_index=3
    )
    assert to_wire(StateEvent(value="waiting_patiently")) == {
        "type": "state",
        "value": "waiting_patiently",
    }
    assert to_wire(LatencyEvent(ms=812.5)) == {"type": "latency", "ms": 812.5}


def test_full_exchange_produces_states_transcripts_and_latency() -> None:
    t = CallEventTracker()
    assert states(t.call_started()) == ["listening"]
    # Profe salue.
    assert states(t.bot_started_speaking(0.0)) == ["speaking"]
    assert t.bot_text("¡Hola, Cantin!")[0].final is False
    t.bot_text("¿Qué tal tu día?")
    [greeting] = t.bot_turn_ended()
    assert greeting == TranscriptEvent(
        speaker="teacher", text="¡Hola, Cantin! ¿Qué tal tu día?", final=True, turn_index=0
    )
    assert states(t.bot_stopped_speaking(2.0)) == ["listening"]
    assert t.latencies_ms == []  # pas de latence pour le salut

    # L'élève parle, fait une pause, reprend, puis finit.
    assert t.user_started_speaking(3.0) == []  # déjà en écoute
    t.user_paused(5.3, stop_secs=0.3)
    [interim] = t.user_transcript(" Ayer fui ")
    assert interim == TranscriptEvent(speaker="user", text="Ayer fui", final=False, turn_index=1)
    assert states(t.tick(5.3 + WAITING_DISPLAY_DELAY_S + 0.01)) == ["waiting_patiently"]
    assert states(t.user_started_speaking(6.0)) == ["listening"]
    t.user_paused(7.3, stop_secs=0.3)  # la parole s'est arrêtée à 7,0 s
    [interim2] = t.user_transcript("al mercado.")
    assert interim2.text == "Ayer fui al mercado." and interim2.turn_index == 1

    events, utterance = t.user_turn_ended(7.4)
    assert states(events) == ["thinking"]
    final = [e for e in events if isinstance(e, TranscriptEvent)]
    assert final == [
        TranscriptEvent(speaker="user", text="Ayer fui al mercado.", final=True, turn_index=1)
    ]
    assert utterance is not None
    assert utterance.turn_index == 1
    assert utterance.context == "Profe: ¡Hola, Cantin! ¿Qué tal tu día?"

    events = t.bot_started_speaking(8.2)
    assert states(events) == ["speaking"]
    [latency] = [e for e in events if isinstance(e, LatencyEvent)]
    assert latency.ms == 1200.0  # 8,2 s − 7,0 s
    t.bot_text("¡Qué bien!")
    [reply] = t.bot_turn_ended("¡Qué bien! ¿Qué compraste?")
    assert reply.turn_index == 2 and reply.text == "¡Qué bien! ¿Qué compraste?"


def test_aggregated_text_from_pipecat_wins_over_accumulated() -> None:
    t = CallEventTracker()
    t.user_transcript("ayer fui")
    events, utterance = t.user_turn_ended(1.0, "Ayer fui al cine.")
    assert utterance.text == "Ayer fui al cine."
    assert [e.text for e in events if isinstance(e, TranscriptEvent)] == ["Ayer fui al cine."]


def test_empty_turn_has_no_transcript_and_no_utterance() -> None:
    t = CallEventTracker()
    t.call_started()
    events, utterance = t.user_turn_ended(1.0, "  ")
    assert utterance is None
    assert all(not isinstance(e, TranscriptEvent) for e in events)
    assert t.lines == []


def test_waiting_patiently_needs_a_long_enough_pause() -> None:
    t = CallEventTracker()
    t.call_started()
    t.user_started_speaking(0.0)
    t.user_paused(1.0, stop_secs=0.2)
    assert t.tick(1.0 + WAITING_DISPLAY_DELAY_S / 2) == []
    t.user_turn_ended(1.1)  # Smart Turn a conclu vite : pas d'état intermédiaire
    assert t.tick(5.0) == []
    assert t.state == "thinking"


def test_interruption_returns_to_listening_and_keeps_partial_reply() -> None:
    t = CallEventTracker()
    t.call_started()
    t.user_started_speaking(0.0)
    t.user_paused(1.0, stop_secs=0.2)
    t.user_turn_ended(1.0, "Hola")
    t.bot_started_speaking(1.5)
    t.bot_text("Hola, ¿cómo")
    # L'élève coupe la parole à Profe.
    assert states(t.user_started_speaking(2.0)) == ["listening"]
    [partial] = t.bot_turn_ended("Hola, ¿cómo")
    assert partial.final and partial.speaker == "teacher" and partial.turn_index == 1
    assert t.bot_stopped_speaking(2.1) == []  # déjà en écoute


def test_latency_measured_once_per_user_turn() -> None:
    t = CallEventTracker()
    t.user_started_speaking(0.0)
    t.user_paused(1.0, stop_secs=0.5)
    t.user_turn_ended(1.2, "Hola")
    t.bot_started_speaking(2.0)
    t.bot_stopped_speaking(3.0)
    second = t.bot_started_speaking(4.0)  # deuxième prise de parole sans tour de l'élève
    assert not any(isinstance(e, LatencyEvent) for e in second)
    assert t.latencies_ms == [1500.0]


def test_context_is_limited_to_last_lines() -> None:
    t = CallEventTracker(context_lines=2)
    for i in range(3):
        t.user_turn_ended(float(i), f"frase {i}")
        t.bot_turn_ended(f"respuesta {i}")
    _, utterance = t.user_turn_ended(10.0, "última")
    assert utterance.turn_index == 6
    assert utterance.context == "Alumno: frase 2\nProfe: respuesta 2"


def test_whole_turn_transcript_replaces_the_subtitle() -> None:
    # Point 1 : Whisper retranscrit le tour entier, le sous-titre est remplacé.
    t = CallEventTracker()
    t.user_transcript("Me gusta mucho...", replace=True)
    [event] = t.user_transcript("Me gusta mucho la comida mexicana.", replace=True)
    assert event.text == "Me gusta mucho la comida mexicana." and not event.final
    [event] = t.user_transcript("y el cine")
    assert event.text == "Me gusta mucho la comida mexicana. y el cine"
