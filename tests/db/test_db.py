"""Tests de la base : schéma, migrations, catalogue et fonctions d'accès."""

import json
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.db import repository as repo
from app.db.catalog import SCENARIOS, SKILLS_TREE
from app.db.connection import connect
from app.db.demo import seed_demo
from app.db.models import AppSettingsUpdate, OnboardingRequest, ReportCard
from app.db.schema import SCHEMA_VERSION, current_version, migrate
from app.shared.types import (
    ErrorCategory,
    ErrorItem,
    Mission,
    SessionReport,
    SkillScore,
    VocabItem,
)

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)

REQUIRED_TABLES = {
    "profile", "settings", "sessions", "errors", "vocab", "reviews", "exams", "memories",
    "scenarios", "skills_tree", "report_cards",
}


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connection = connect(tmp_path / "nested" / "dir" / "test.db")
    yield connection
    connection.close()


def error(item_id: str, original: str = "Soy cansada.", turn: int = 1) -> ErrorItem:
    return ErrorItem(
        id=item_id, original=original, correction="Estoy cansada.",
        explanation_fr="État passager.", category=ErrorCategory.SER_ESTAR, severity=2,
        turn_index=turn,
    )


def report(session_id: str, date: datetime, *, errors=(), vocab=(), grade=12.0) -> SessionReport:
    return SessionReport(
        session_id=session_id, date=repo.to_iso(date), mode="free", duration_sec=600,
        target_level="B1.1", grade20=grade,
        skills=[SkillScore(skill=s, grade20=grade, level="B1", trend="flat")
                for s in ("listening", "fluency", "grammar", "vocabulary", "pronunciation",
                          "interaction")],
        teacher_comment_fr="Bien.", top_errors=list(errors)[:3], all_errors=list(errors),
        new_vocab=list(vocab), transcript=[], xp_gained=50,
    )


# ---------------------------------------------------------------------------
# Schéma et migrations
# ---------------------------------------------------------------------------


def test_connect_creates_file_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "platicame.db"
    conn = connect(path)
    try:
        assert path.exists()
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert REQUIRED_TABLES <= tables
        assert current_version(conn) == SCHEMA_VERSION
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()


def test_reconnect_is_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "platicame.db"
    connect(path).close()
    conn = connect(path)
    try:
        assert migrate(conn) == SCHEMA_VERSION
        assert conn.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0] == len(SCENARIOS)
        assert conn.execute("SELECT COUNT(*) FROM skills_tree").fetchone()[0] == len(SKILLS_TREE)
    finally:
        conn.close()


def test_newer_database_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "future.db"
    raw = sqlite3.connect(path)
    raw.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    raw.close()
    with pytest.raises(RuntimeError):
        connect(path)


def test_columns_required_by_the_brief(conn: sqlite3.Connection) -> None:
    def columns(table: str) -> set[str]:
        return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}

    assert {"date", "mode", "duration_sec", "grade20", "report_json"} <= columns("sessions")
    assert {"session_id", "category", "occurrences"} <= columns("errors")
    assert "card_state" in columns("reviews")
    assert "report_json" in columns("exams")
    assert {"session_id", "text"} <= columns("memories")


# ---------------------------------------------------------------------------
# Profil et paramètres
# ---------------------------------------------------------------------------


def test_profile_defaults_without_onboarding(conn: sqlite3.Connection) -> None:
    profile = repo.build_profile(conn, now=NOW)
    assert profile.name == ""
    assert profile.global_level == "A1.1"
    assert profile.streak_days == 0
    assert profile.xp == 0
    assert profile.daily_mission is None
    assert profile.next_exam.unlocked is False


def test_onboarding_level_and_mission(conn: sqlite3.Connection) -> None:
    repo.save_onboarding(conn, OnboardingRequest(name="  Ana ", goal="dele"), now=NOW)
    repo.set_profile_level(conn, "B2.2", 1.7, now=NOW)
    repo.set_daily_mission(conn, Mission(text="Usa el condicional", done=True), now=NOW)
    profile = repo.build_profile(conn, now=NOW)
    assert profile.name == "Ana"
    assert profile.global_level == "B2.2"
    assert profile.progress_to_next == 1.0  # borné à 1
    assert profile.daily_mission == Mission(text="Usa el condicional", done=True)
    assert profile.next_exam.target_level == "C1"
    repo.set_daily_mission(conn, None, now=NOW)
    assert repo.build_profile(conn, now=NOW).daily_mission is None


def test_settings_partial_update_ignores_null_for_required(conn: sqlite3.Connection) -> None:
    repo.update_settings(conn, AppSettingsUpdate(voice="es-AR-female-1", speech_rate=1.2))
    settings = repo.update_settings(conn, AppSettingsUpdate(voice=None, show_latency=True))
    assert settings.voice == "es-AR-female-1"
    assert settings.speech_rate == 1.2
    assert settings.show_latency is True
    assert repo.get_app_settings(conn) == settings


def test_unknown_stored_setting_is_ignored(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO settings VALUES ('ancien', '1')")
    assert repo.get_app_settings(conn).voice


# ---------------------------------------------------------------------------
# Sessions, erreurs, vocabulaire
# ---------------------------------------------------------------------------


def test_session_lifecycle(conn: sqlite3.Connection) -> None:
    session_id = repo.create_session(conn, "debate", review_ids=["r1"], now=NOW)
    row = repo.get_session(conn, session_id)
    assert row["status"] == "started"
    assert row["target_level"] == "A1.1"
    assert json.loads(row["review_ids_json"]) == ["r1"]
    assert repo.get_session_report(conn, session_id) is None

    repo.end_session(conn, session_id, 615, now=NOW)
    assert repo.get_session(conn, session_id)["status"] == "ended"

    repo.save_session_report(conn, report(session_id, NOW), now=NOW)
    row = repo.get_session(conn, session_id)
    assert row["status"] == "reported"
    assert row["grade20"] == 12.0
    assert repo.get_session_report(conn, session_id).session_id == session_id
    repo.end_session(conn, session_id, 700, now=NOW)  # ne repasse pas à « ended »
    assert repo.get_session(conn, session_id)["status"] == "reported"


def test_save_report_without_prior_session(conn: sqlite3.Connection) -> None:
    repo.save_session_report(conn, report("s_x", NOW), now=NOW)
    assert [r.session_id for r in repo.list_session_reports(conn)] == ["s_x"]


def test_errors_occurrences_and_idempotence(conn: sqlite3.Connection) -> None:
    repo.save_session_report(conn, report("s1", NOW, errors=[error("e1")]), now=NOW)
    later = NOW + timedelta(days=1)
    second = report("s2", later, errors=[error("e2", "soy  CANSADA !"), error("e3", "Otra.", 3)])
    repo.save_session_report(conn, second, now=later)
    # Le correcteur a pu enregistrer les erreurs avant le bilan : pas de doublon.
    assert repo.add_errors(conn, "s2", [error("e2")], now=later) == 0

    rows = {r["id"]: r["occurrences"] for r in conn.execute("SELECT id, occurrences FROM errors")}
    assert rows == {"e1": 1, "e2": 2, "e3": 1}
    assert [e.id for e in repo.list_errors(conn, "s2")] == ["e2", "e3"]
    assert repo.error_category_counts(conn) == [("ser_estar", 3)]


def test_vocab_is_deduplicated(conn: sqlite3.Connection) -> None:
    item = VocabItem(word="chévere", translation_fr="génial", example="¡Qué chévere!")
    assert repo.add_vocab(conn, [item], now=NOW) == 1
    assert repo.add_vocab(conn, [item], now=NOW) == 0
    assert repo.get_vocab_id(conn, "chévere") is not None
    assert repo.get_vocab_id(conn, "inconnu") is None


def test_list_sessions_pagination_and_summary(conn: sqlite3.Connection) -> None:
    for i in range(4):
        repo.save_session_report(
            conn, report(f"s{i}", NOW + timedelta(days=i), errors=[error(f"e{i}")]), now=NOW
        )
    page = repo.list_session_reports(conn, limit=2, offset=1)
    assert [r.session_id for r in page] == ["s2", "s1"]
    assert all(r.all_errors == [] and r.transcript == [] for r in page)
    assert all(r.top_errors for r in page)
    full = repo.list_session_reports(conn, summary=False)
    assert all(r.all_errors for r in full)


def test_streak_counts_consecutive_days(conn: sqlite3.Connection) -> None:
    for days_ago in (0, 1, 2, 4):
        repo.save_session_report(conn, report(f"s{days_ago}", NOW - timedelta(days=days_ago)))
    assert repo.build_profile(conn, now=NOW).streak_days == 3
    # Pas encore d'appel aujourd'hui : la série d'hier compte toujours.
    assert repo.build_profile(conn, now=NOW + timedelta(days=1)).streak_days == 3
    assert repo.build_profile(conn, now=NOW + timedelta(days=2)).streak_days == 0


# ---------------------------------------------------------------------------
# Révisions, souvenirs, parcours, bulletins
# ---------------------------------------------------------------------------


def test_reviews_due_and_answer(conn: sqlite3.Connection) -> None:
    due_id = repo.create_review(conn, "vocab", "chamba", "boulot", now=NOW)
    later_id = repo.create_review(
        conn, "vocab", "ahorita", "tout de suite", due_at=NOW + timedelta(days=2), now=NOW
    )
    assert [r.id for r in repo.list_due_reviews(conn, now=NOW)] == [due_id]
    assert repo.count_due_reviews(conn, now=NOW + timedelta(days=3)) == 2

    repo.record_review_answer(
        conn, due_id, True, next_due_at=NOW + timedelta(days=1), card_state={"reps": 1}, now=NOW
    )
    row = repo.get_review(conn, due_id)
    assert json.loads(row["card_state"]) == {"reps": 1}
    assert row["last_knew"] == 1
    assert repo.list_due_reviews(conn, now=NOW) == []
    assert later_id


def test_review_linked_to_error_has_category(conn: sqlite3.Connection) -> None:
    repo.save_session_report(conn, report("s1", NOW, errors=[error("e1")]), now=NOW)
    repo.create_review(conn, "error", "Soy cansada.", "Estoy cansada.", error_id="e1", now=NOW)
    item = repo.list_due_reviews(conn, now=NOW)[0]
    assert item.category == ErrorCategory.SER_ESTAR
    assert item.session_id == "s1"


def test_memories_order(conn: sqlite3.Connection) -> None:
    for i in range(3):
        repo.add_memory(conn, f"souvenir {i}", now=NOW + timedelta(minutes=i))
    assert repo.recent_memories(conn, limit=2) == ["souvenir 1", "souvenir 2"]


def test_skill_node_update(conn: sqlite3.Connection) -> None:
    repo.update_skill_node(conn, "b1-opinion", "in_progress", 1.5)
    node = repo.get_skill_node(conn, "b1-opinion")
    assert node["state"] == "in_progress" and node["mastery"] == 1.0


def test_report_cards_upsert_and_filter(conn: sqlite3.Connection) -> None:
    card = ReportCard(
        id="week-1", period="week", start_date="2026-12-07", end_date="2026-12-13",
        label="Semaine", sessions_count=0, total_minutes=0, average_grade20=None, skills=[],
        appreciation_fr="", objective_fr="", strengths_fr=[], weaknesses_fr=[],
    )
    repo.save_report_card(conn, card, now=NOW)
    repo.save_report_card(conn, card.model_copy(update={"label": "Modifié"}), now=NOW)
    assert [c.label for c in repo.list_report_cards(conn)] == ["Modifié"]
    assert repo.list_report_cards(conn, "month") == []


def test_scenario_lookup(conn: sqlite3.Connection) -> None:
    assert repo.get_scenario(conn, "mercado-lima").city == "Lima"
    assert repo.get_scenario(conn, "inconnu") is None


# ---------------------------------------------------------------------------
# Données de démonstration
# ---------------------------------------------------------------------------


def test_seed_demo(conn: sqlite3.Connection) -> None:
    summary = seed_demo(conn, now=NOW)
    assert summary["sessions"] == 11
    calls = repo.list_session_reports(conn, mode="free") + repo.list_session_reports(
        conn, mode="roleplay"
    )
    assert calls
    assert len(repo.list_session_reports(conn, limit=100)) == 11
    assert len(repo.list_exam_reports(conn)) == 1
    assert len(repo.recent_memories(conn, limit=20)) == 10
    assert repo.count_due_reviews(conn, now=NOW) > 0
    profile = repo.build_profile(conn, now=NOW)
    assert profile.name == "Camille"
    assert profile.streak_days == 4
    assert profile.placement_done
