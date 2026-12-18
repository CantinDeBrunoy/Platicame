"""Tests de la persistance SQLite (migration V3), du raccord avec l'API et avec le prompt."""

import logging
import sqlite3
from collections.abc import Iterator
from datetime import timedelta

import pytest

from app.curriculum import store
from app.curriculum.bridge import scenarios, skills_tree
from app.curriculum.models import Curriculum
from app.curriculum.planner import apply_placement, plan_next_call, record_call
from app.curriculum.state import LearnerState
from app.db.connection import connect
from app.voice.tutor_prompt import TutorProfile, build_tutor_prompt
from tests.curriculum.factories import START, simulate, small_curriculum

CUR = small_curriculum()


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = connect(":memory:")
    yield connection
    connection.close()


def test_migration_creates_the_curriculum_tables(conn):
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"curriculum_calls", "curriculum_units"} <= tables


def test_calls_and_units_round_trip(conn):
    state = LearnerState()
    now = START
    for grade in (16, 15, 17, 16, 14):
        plan = plan_next_call(state, now, curriculum=CUR)
        update = record_call(state, plan, grade, now, mission_done=True, session_id="s1",
                             curriculum=CUR)
        store.save_update(conn, update)
        state = update.state
        now += timedelta(days=1)
    loaded = store.load_state(conn, cefr_level="A1")
    assert loaded == state
    assert plan_next_call(loaded, now, curriculum=CUR) == plan_next_call(state, now, curriculum=CUR)


def test_placement_is_saved(conn):
    state = apply_placement(LearnerState(), "A2.1", curriculum=CUR)
    store.save_units(conn, state, START)
    loaded = store.load_state(conn, cefr_level="A2")
    assert loaded.units == state.units


def test_skills_tree_states_and_mastery():
    _, state = simulate(CUR, lambda i, p: 16, 6)  # u1 validée, u2 commencée
    tree = {level.level: level.skills for level in skills_tree(CUR, state)}
    nodes = {n.id: n for n in tree["A1"]}
    assert nodes["u1"].state == "validated" and nodes["u1"].mastery == 1.0
    assert nodes["u2"].state == "in_progress" and 0 < nodes["u2"].mastery < 1
    assert nodes["u3"].state == "in_progress" and nodes["u3"].mastery == 0
    assert nodes["p1"].state == "locked"
    assert [n.state for n in tree["A2"]] == ["locked"]


def test_scenarios_only_for_playable_units():
    _, state = simulate(CUR, lambda i, p: 16, 4)
    ids = {s.id for s in scenarios(CUR, state)}
    assert {"u1-rp1", "u2-rp1", "u3-rp1"} <= ids
    assert not any(i.startswith(("p1", "u4")) for i in ids)
    assert not any(i.endswith("mision") for i in ids)


@pytest.mark.parametrize("calls", [0, 1, 3])
def test_plan_fills_the_tutor_prompt(calls):
    """Leçon (bloc skill), jeu de rôle et mission (bloc roleplay) : aucune variable manquante
    dans prompts/04_tutor.md (sauf {{vocabulario}}, qui sera ajoutée en T09)."""
    _, state = simulate(CUR, lambda i, p: 16, calls)
    plan = plan_next_call(state, START + timedelta(days=calls), curriculum=CUR)
    profile = TutorProfile(repasos=plan.repasos, mision=plan.mision, extra=plan.tutor_extra)
    prompt = build_tutor_prompt(profile, plan.tutor_mode)
    if plan.tutor_mode == "roleplay":
        assert plan.roleplay.character.name in prompt
    else:
        assert plan.tutor_extra["competencia"] in prompt


def test_free_conversation_prompt_and_round_trip(conn):
    empty = Curriculum(sub_levels=[])
    plan = plan_next_call(LearnerState(), START, curriculum=empty)
    profile = TutorProfile(repasos=plan.repasos, mision=plan.mision, extra=plan.tutor_extra)
    assert "CONVERSACIÓN LIBRE" in build_tutor_prompt(profile, plan.tutor_mode)
    update = record_call(LearnerState(), plan, 14, START, curriculum=empty)
    store.save_update(conn, update)
    assert store.load_state(conn) == update.state


def test_corrupted_unit_card_is_ignored_and_recreated(conn, caplog):
    _, state = simulate(CUR, lambda i, p: 16, 4)  # u1 validée, avec sa carte
    store.save_units(conn, state, START)
    with conn:
        conn.execute("UPDATE curriculum_units SET card_state = '{cassé' WHERE unit_id = 'u1'")
    with caplog.at_level(logging.WARNING, logger="app.curriculum.store"):
        loaded = store.load_state(conn)
    assert "illisible" in caplog.text
    card = loaded.units["u1"].card
    assert card is not None and card.due > state.units["u1"].validated_at
    plan_next_call(loaded, START + timedelta(days=30), curriculum=CUR)  # ne plante pas
