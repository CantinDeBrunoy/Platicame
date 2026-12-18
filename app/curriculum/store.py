"""Lecture et écriture de l'avancement dans SQLite (tables de la migration V3 d'app/db/schema.py).

Usage type (branchement prévu en T09) :

    state = load_state(conn, cefr_level="A1", review_cards=cartes_srs)
    plan = plan_next_call(state, now)
    ... appel, puis notes de l'évaluateur ...
    update = record_call(state, plan, grade20, now, mission_done=..., session_id=...)
    save_update(conn, update)
    # update.new_vocab : mots essentiels à mettre en cartes FSRS (app.srs.new_vocab_card)
"""

import logging
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime

import fsrs
from pydantic import ValidationError

from app.curriculum.planner import CallUpdate
from app.curriculum.state import CallRecord, LearnerState, UnitCard, UnitProgress
from app.shared.types import CefrLevel
from app.srs import SrsCard


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


logger = logging.getLogger(__name__)


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _load_card(row: sqlite3.Row) -> UnitCard | None:
    """Carte « unité » de la ligne. Un `card_state` illisible (JSON cassé, champ inconnu…) est
    ignoré avec un avertissement : pour une unité validée, une carte neuve est recréée (notée
    HARD à la date de validation, donc vite due) ; elle sera réenregistrée au prochain appel
    de l'unité."""
    raw = row["card_state"]
    if not raw:
        return None
    try:
        return UnitCard.model_validate_json(raw)
    except ValidationError:
        logger.warning(
            "curriculum_units.card_state illisible pour %s : carte recréée", row["unit_id"]
        )
    validated_at = _parse(row["validated_at"])
    if validated_at is None:
        return None
    return UnitCard.first(fsrs.Rating.Hard, validated_at)


def load_state(
    conn: sqlite3.Connection,
    *,
    cefr_level: CefrLevel = "A1",
    review_cards: Iterable[SrsCard] = (),
) -> LearnerState:
    """État de l'élève : historique, unités validées, niveau CECR et cartes de révision."""
    history = tuple(
        CallRecord(
            at=row["at"],
            kind=row["kind"],
            unit_id=row["unit_id"],
            roleplay_id=row["roleplay_id"],
            grade20=row["grade20"],
            mission_done=None if row["mission_done"] is None else bool(row["mission_done"]),
            chosen=bool(row["chosen"]),
            session_id=row["session_id"],
        )
        for row in conn.execute("SELECT * FROM curriculum_calls ORDER BY id")
    )
    units = {
        row["unit_id"]: UnitProgress(
            unit_id=row["unit_id"],
            acquired=bool(row["acquired"]),
            validated_at=_parse(row["validated_at"]),
            card=_load_card(row),
        )
        for row in conn.execute("SELECT * FROM curriculum_units ORDER BY unit_id")
    }
    return LearnerState(
        cefr_level=cefr_level, history=history, units=units, review_cards=tuple(review_cards)
    )


def save_unit(conn: sqlite3.Connection, progress: UnitProgress, now: datetime) -> None:
    """Crée ou remplace la ligne d'une unité (sans valider la transaction)."""
    conn.execute(
        "INSERT INTO curriculum_units (unit_id, acquired, validated_at, card_state, due_at,"
        " updated_at) VALUES (?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (unit_id) DO UPDATE SET acquired = excluded.acquired,"
        " validated_at = excluded.validated_at, card_state = excluded.card_state,"
        " due_at = excluded.due_at, updated_at = excluded.updated_at",
        (
            progress.unit_id,
            int(progress.acquired),
            _iso(progress.validated_at) if progress.validated_at else None,
            progress.card.model_dump_json() if progress.card else None,
            _iso(progress.card.due) if progress.card else None,
            _iso(now),
        ),
    )


def save_update(conn: sqlite3.Connection, update: CallUpdate) -> None:
    """Enregistre l'appel noté et l'unité qu'il a changée, en une transaction."""
    record = update.record
    with conn:
        conn.execute(
            "INSERT INTO curriculum_calls (at, kind, unit_id, roleplay_id, grade20, mission_done,"
            " chosen, session_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                _iso(record.at),
                record.kind,
                record.unit_id,
                record.roleplay_id,
                record.grade20,
                None if record.mission_done is None else int(record.mission_done),
                int(record.chosen),
                record.session_id,
            ),
        )
        progress = update.state.units.get(record.unit_id)
        if progress is not None:
            save_unit(conn, progress, record.at)


def save_units(conn: sqlite3.Connection, state: LearnerState, now: datetime) -> None:
    """Enregistre toutes les unités de l'état (après `apply_placement`, par exemple)."""
    with conn:
        for progress in state.units.values():
            save_unit(conn, progress, now)
