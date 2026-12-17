"""Fonctions d'accès à la base : lecture et écriture des données de Platícame.

Toutes les fonctions prennent une connexion ouverte par `app.db.connection.connect` et, pour
celles qui dépendent de l'heure, un paramètre `now` optionnel (UTC) pour les tests.

Utilisateurs prévus :
- l'API REST (T02) ;
- le correcteur (T03) : `add_errors` (id unique par session) ;
- les notes (T04) : `save_session_report`, `save_exam_report`, `set_profile_level`,
  `save_report_card`, `update_skill_node`, `set_daily_mission` ;
- la voix (T05) : `create_session`, `end_session` ;
- les révisions (T06) : `create_review`, `list_due_reviews`, `get_review`,
  `record_review_answer`.
"""

import json
import logging
import re
import sqlite3
import unicodedata
import uuid
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, get_args

from app.db.models import (
    AppSettings,
    AppSettingsUpdate,
    OnboardingRequest,
    OnboardingResponse,
    Period,
    ReportCard,
    ReviewItem,
    ReviewKind,
    Scenario,
    SkillNode,
    SkillNodeState,
    SkillsTreeLevel,
)
from app.shared.types import (
    CefrLevel,
    ErrorItem,
    ExamCondition,
    ExamReport,
    ExamType,
    Mission,
    NextExam,
    Profile,
    SessionMode,
    SessionReport,
    SkillId,
    SkillScore,
    Trend,
    VocabItem,
)

CEFR_LEVELS: tuple[CefrLevel, ...] = get_args(CefrLevel)
SKILL_IDS: tuple[SkillId, ...] = get_args(SkillId)
DEFAULT_LEVEL = "A1.1"

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------


def utcnow() -> datetime:
    """Heure courante en UTC, à la seconde."""
    return datetime.now(UTC).replace(microsecond=0)


def to_iso(moment: datetime) -> str:
    """Horodatage ISO 8601 en UTC, format unique de la base (comparable comme texte)."""
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    """Identifiant unique lisible, ex. « s_3f2a… »."""
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def normalize_text(text: str) -> str:
    """Forme normalisée d'une phrase pour repérer une même erreur : minuscules, sans
    ponctuation ni espaces multiples (les accents sont conservés : ils comptent en espagnol)."""
    text = unicodedata.normalize("NFC", text).casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def _now(now: datetime | None) -> datetime:
    return now if now is not None else utcnow()


# ---------------------------------------------------------------------------
# Profil
# ---------------------------------------------------------------------------


def get_profile_row(conn: sqlite3.Connection) -> sqlite3.Row | None:
    """Ligne brute du profil, ou None avant l'onboarding."""
    return conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()


def _ensure_profile(conn: sqlite3.Connection, now: datetime) -> None:
    stamp = to_iso(now)
    conn.execute(
        "INSERT OR IGNORE INTO profile (id, created_at, updated_at) VALUES (1, ?, ?)",
        (stamp, stamp),
    )


def save_onboarding(
    conn: sqlite3.Connection, request: OnboardingRequest, *, now: datetime | None = None
) -> OnboardingResponse:
    """Enregistre les choix de l'onboarding dans le profil et reporte accent et voix dans les
    paramètres, en une seule transaction."""
    moment = _now(now)
    with conn:
        _ensure_profile(conn, moment)
        conn.execute(
            "UPDATE profile SET name = ?, accent = ?, voice = ?, goal = ?, daily_minutes = ?,"
            " onboarded = 1, updated_at = ? WHERE id = 1",
            (
                request.name.strip(),
                request.accent,
                request.voice,
                request.goal,
                request.daily_minutes,
                to_iso(moment),
            ),
        )
        update = AppSettingsUpdate(accent=request.accent, voice=request.voice or None)
        _write_settings(conn, update)
    return OnboardingResponse(
        name=request.name.strip(),
        accent=request.accent,
        voice=request.voice,
        goal=request.goal,
        daily_minutes=request.daily_minutes,
    )


def set_profile_level(
    conn: sqlite3.Connection,
    global_level: str,
    progress_to_next: float,
    *,
    now: datetime | None = None,
) -> None:
    """Met à jour le niveau global et la progression (calculés par T04)."""
    moment = _now(now)
    with conn:
        _ensure_profile(conn, moment)
        conn.execute(
            "UPDATE profile SET global_level = ?, progress_to_next = ?, updated_at = ?"
            " WHERE id = 1",
            (global_level, min(max(progress_to_next, 0.0), 1.0), to_iso(moment)),
        )


def set_daily_mission(
    conn: sqlite3.Connection, mission: Mission | None, *, now: datetime | None = None
) -> None:
    """Enregistre (ou efface avec None) la mission du jour."""
    moment = _now(now)
    with conn:
        _ensure_profile(conn, moment)
        conn.execute(
            "UPDATE profile SET daily_mission_json = ?, updated_at = ? WHERE id = 1",
            (mission.model_dump_json() if mission else None, to_iso(moment)),
        )


def _next_cefr(level: str) -> CefrLevel:
    cefr = level.split(".")[0]
    index = CEFR_LEVELS.index(cefr) if cefr in CEFR_LEVELS else 0
    return CEFR_LEVELS[min(index + 1, len(CEFR_LEVELS) - 1)]


def _round_half(value: float) -> float:
    return round(value * 2) / 2


def _trend(recent: Sequence[float], previous: Sequence[float]) -> Trend:
    if not recent or not previous:
        return "flat"
    delta = sum(recent) / len(recent) - sum(previous) / len(previous)
    if delta >= 0.5:
        return "up"
    if delta <= -0.5:
        return "down"
    return "flat"


def _streak_days(conn: sqlite3.Connection, today: date) -> int:
    """Nombre de jours consécutifs avec au moins une session, jusqu'à aujourd'hui (ou hier)."""
    days = {
        date.fromisoformat(row[0][:10])
        for row in conn.execute("SELECT date FROM sessions WHERE status != 'started'")
    }
    current = today if today in days else today - timedelta(days=1)
    streak = 0
    while current in days:
        streak += 1
        current -= timedelta(days=1)
    return streak


def build_profile(conn: sqlite3.Connection, *, now: datetime | None = None) -> Profile:
    """Assemble le Profile servi par GET /api/profile.

    TODO T04 : les valeurs dérivées ci-dessous sont des calculs SIMPLES et provisoires
    (moyennes non pondérées, tendance naïve, conditions d'examen approximatives). Les vraies
    règles de notation (moyenne pondérée, niveau, déblocage de l'examen) sont dans T04.
    """
    moment = _now(now)
    row = get_profile_row(conn)
    global_level = row["global_level"] if row else DEFAULT_LEVEL
    cefr = global_level.split(".")[0]

    reports = [
        SessionReport.model_validate_json(r[0])
        for r in conn.execute(
            "SELECT report_json FROM sessions WHERE report_json IS NOT NULL AND mode != 'exam'"
            " ORDER BY date DESC LIMIT 10"
        )
    ]
    if not reports:  # avant le premier appel : les notes de l'examen de départ, s'il existe
        reports = [
            ExamReport.model_validate_json(r[0])
            for r in conn.execute("SELECT report_json FROM exams ORDER BY date DESC LIMIT 1")
        ]

    # TODO T04 : moyenne par compétence sur les 5 derniers appels, tendance vs les 5 d'avant.
    skills: list[SkillScore] = []
    for skill in SKILL_IDS:
        scores = [s for report in reports for s in report.skills if s.skill == skill]
        recent, previous = scores[:5], scores[5:10]
        grades = [s.grade20 for s in recent]
        skills.append(
            SkillScore(
                skill=skill,
                grade20=_round_half(sum(grades) / len(grades)) if grades else 0.0,
                level=recent[0].level if recent else cefr,
                trend=_trend(grades, [s.grade20 for s in previous]),
            )
        )

    # TODO T04 : conditions réelles de déblocage (moyenne pondérée au niveau actuel).
    last_five = [r.grade20 for r in reports if not isinstance(r, ExamReport)][:5]
    average = sum(last_five) / len(last_five) if last_five else 0.0
    level_skills = conn.execute(
        "SELECT COUNT(*), SUM(state = 'validated') FROM skills_tree WHERE level = ?", (cefr,)
    ).fetchone()
    total_skills, validated_skills = level_skills[0], level_skills[1] or 0
    conditions = [
        ExamCondition(
            label=f"Moyenne ≥ 14/20 sur les 5 derniers appels ({average:.1f}/20)",
            met=len(last_five) >= 5 and average >= 14,
        ),
        ExamCondition(
            label=f"Compétences du niveau {cefr} validées ({validated_skills}/{total_skills})",
            met=total_skills > 0 and validated_skills == total_skills,
        ),
    ]
    placement_done = (
        conn.execute("SELECT 1 FROM exams WHERE exam_type = 'placement' LIMIT 1").fetchone()
        is not None
    )
    xp = conn.execute("SELECT COALESCE(SUM(xp_gained), 0) FROM sessions").fetchone()[0]
    mission_json = row["daily_mission_json"] if row else None

    return Profile(
        name=row["name"] if row else "",
        global_level=global_level,
        progress_to_next=row["progress_to_next"] if row else 0.0,
        skills=skills,
        streak_days=_streak_days(conn, moment.date()),
        xp=int(xp),
        placement_done=placement_done,
        due_reviews=count_due_reviews(conn, now=moment),
        daily_mission=Mission.model_validate_json(mission_json) if mission_json else None,
        next_exam=NextExam(
            target_level=_next_cefr(global_level),
            unlocked=all(c.met for c in conditions),
            conditions=conditions,
        ),
    )


# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------

# Champs de AppSettings qui acceptent null (les autres ignorent un null envoyé par PUT).
_NULLABLE_SETTINGS = {"llm_model", "input_device_id", "output_device_id"}


def get_app_settings(conn: sqlite3.Connection) -> AppSettings:
    """Paramètres enregistrés, complétés par les valeurs par défaut."""
    stored = {
        row["key"]: json.loads(row["value_json"])
        for row in conn.execute("SELECT key, value_json FROM settings")
    }
    known = {k: v for k, v in stored.items() if k in AppSettings.model_fields}
    return AppSettings.model_validate(known)


def update_settings(conn: sqlite3.Connection, update: AppSettingsUpdate) -> AppSettings:
    """Applique une mise à jour partielle des paramètres et renvoie l'ensemble à jour."""
    with conn:
        return _write_settings(conn, update)


def _write_settings(conn: sqlite3.Connection, update: AppSettingsUpdate) -> AppSettings:
    """Écrit une mise à jour partielle des paramètres, dans la transaction en cours."""
    changes = {
        key: value
        for key, value in update.model_dump(exclude_unset=True, by_alias=False).items()
        if value is not None or key in _NULLABLE_SETTINGS
    }
    merged = get_app_settings(conn).model_dump(by_alias=False) | changes
    settings = AppSettings.model_validate(merged)  # revalide l'ensemble avant d'écrire
    conn.executemany(
        "INSERT INTO settings (key, value_json) VALUES (?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value_json = excluded.value_json",
        [(key, json.dumps(getattr(settings, key))) for key in changes],
    )
    return settings


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


def create_session(
    conn: sqlite3.Connection,
    mode: SessionMode,
    *,
    exam_type: ExamType | None = None,
    scenario_id: str | None = None,
    skill_id: str | None = None,
    review_ids: Sequence[str] | None = None,
    target_level: str | None = None,
    session_id: str | None = None,
    now: datetime | None = None,
) -> str:
    """Crée une session « started » et renvoie son id. Le niveau visé par défaut est le niveau
    global du profil."""
    moment = _now(now)
    if target_level is None:
        row = get_profile_row(conn)
        target_level = row["global_level"] if row else DEFAULT_LEVEL
    session_id = session_id or new_id("s")
    stamp = to_iso(moment)
    with conn:
        conn.execute(
            "INSERT INTO sessions (id, date, mode, status, target_level, exam_type, scenario_id,"
            " skill_id, review_ids_json, created_at, updated_at)"
            " VALUES (?, ?, ?, 'started', ?, ?, ?, ?, ?, ?, ?)",
            (
                session_id,
                stamp,
                mode,
                target_level,
                exam_type,
                scenario_id,
                skill_id,
                json.dumps(list(review_ids)) if review_ids is not None else None,
                stamp,
                stamp,
            ),
        )
    return session_id


def get_session(conn: sqlite3.Connection, session_id: str) -> sqlite3.Row | None:
    """Ligne brute d'une session (y compris sans bilan)."""
    return conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()


def end_session(
    conn: sqlite3.Connection,
    session_id: str,
    duration_sec: int,
    *,
    now: datetime | None = None,
) -> None:
    """Marque une session comme terminée (raccroché), en attendant son bilan."""
    with conn:
        conn.execute(
            "UPDATE sessions SET status = CASE WHEN status = 'reported' THEN status ELSE 'ended'"
            " END, duration_sec = ?, updated_at = ? WHERE id = ?",
            (duration_sec, to_iso(_now(now)), session_id),
        )


def _upsert_session_report(
    conn: sqlite3.Connection, report: SessionReport, extra: dict[str, Any], stamp: str
) -> None:
    """Écrit le bilan d'une session (crée la session si elle n'existe pas encore)."""
    summary = SessionReport.model_validate(
        report.model_dump(include=set(SessionReport.model_fields), by_alias=False)
    )
    conn.execute(
        "INSERT INTO sessions (id, date, mode, status, duration_sec, target_level, grade20,"
        " xp_gained, exam_type, report_json, created_at, updated_at)"
        " VALUES (?, ?, ?, 'reported', ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (id) DO UPDATE SET date = excluded.date, mode = excluded.mode,"
        " status = 'reported', duration_sec = excluded.duration_sec,"
        " target_level = excluded.target_level, grade20 = excluded.grade20,"
        " xp_gained = excluded.xp_gained,"
        " exam_type = COALESCE(excluded.exam_type, sessions.exam_type),"
        " report_json = excluded.report_json, updated_at = excluded.updated_at",
        (
            report.session_id,
            report.date,
            report.mode,
            report.duration_sec,
            report.target_level,
            report.grade20,
            report.xp_gained,
            extra.get("exam_type"),
            summary.model_dump_json(),
            stamp,
            stamp,
        ),
    )


def save_session_report(
    conn: sqlite3.Connection, report: SessionReport, *, now: datetime | None = None
) -> None:
    """Enregistre le bilan d'un appel, avec ses erreurs et son vocabulaire (sans doublons), en
    une seule transaction : tout ou rien."""
    moment = _now(now)
    with conn:
        _upsert_session_report(conn, report, {}, to_iso(moment))
        _insert_errors(conn, report.session_id, report.all_errors, to_iso(moment))
        _insert_vocab(conn, report.new_vocab, report.session_id, to_iso(moment))


def save_exam_report(
    conn: sqlite3.Connection, report: ExamReport, *, now: datetime | None = None
) -> None:
    """Enregistre le bulletin d'un examen (table exams), son résumé de session, ses erreurs et
    son vocabulaire, en une seule transaction."""
    moment = _now(now)
    with conn:
        _upsert_session_report(conn, report, {"exam_type": report.exam_type}, to_iso(moment))
        conn.execute(
            "INSERT INTO exams (id, exam_type, date, result_level, passed, grade20, report_json)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (id) DO UPDATE SET exam_type = excluded.exam_type,"
            " date = excluded.date, result_level = excluded.result_level,"
            " passed = excluded.passed, grade20 = excluded.grade20,"
            " report_json = excluded.report_json",
            (
                report.session_id,
                report.exam_type,
                report.date,
                report.result_level,
                None if report.passed is None else int(report.passed),
                report.grade20,
                report.model_dump_json(),
            ),
        )
        _insert_errors(conn, report.session_id, report.all_errors, to_iso(moment))
        _insert_vocab(conn, report.new_vocab, report.session_id, to_iso(moment))


def _summarize(report: SessionReport) -> SessionReport:
    """Version résumée d'un bilan pour les listes : sans transcription ni liste complète."""
    return report.model_copy(update={"transcript": [], "all_errors": []})


def list_session_reports(
    conn: sqlite3.Connection,
    *,
    limit: int = 50,
    offset: int = 0,
    mode: SessionMode | None = None,
    summary: bool = True,
) -> list[SessionReport]:
    """Bilans des sessions, du plus récent au plus ancien (sessions sans bilan exclues)."""
    query = "SELECT report_json FROM sessions WHERE report_json IS NOT NULL"
    params: list[Any] = []
    if mode is not None:
        query += " AND mode = ?"
        params.append(mode)
    query += " ORDER BY date DESC, id LIMIT ? OFFSET ?"
    params += [limit, offset]
    reports = [SessionReport.model_validate_json(r[0]) for r in conn.execute(query, params)]
    return [_summarize(r) for r in reports] if summary else reports


def get_session_report(conn: sqlite3.Connection, session_id: str) -> SessionReport | None:
    """Bilan complet d'une session, ou None s'il n'existe pas (encore)."""
    row = conn.execute(
        "SELECT report_json FROM sessions WHERE id = ? AND report_json IS NOT NULL",
        (session_id,),
    ).fetchone()
    return SessionReport.model_validate_json(row[0]) if row else None


def list_exam_reports(conn: sqlite3.Connection) -> list[ExamReport]:
    """Bulletins d'examen, du plus récent au plus ancien."""
    return [
        ExamReport.model_validate_json(r[0])
        for r in conn.execute("SELECT report_json FROM exams ORDER BY date DESC, id")
    ]


def get_exam_report(conn: sqlite3.Connection, exam_id: str) -> ExamReport | None:
    """Bulletin d'un examen, ou None."""
    row = conn.execute("SELECT report_json FROM exams WHERE id = ?", (exam_id,)).fetchone()
    return ExamReport.model_validate_json(row[0]) if row else None


# ---------------------------------------------------------------------------
# Erreurs et vocabulaire
# ---------------------------------------------------------------------------


def add_errors(
    conn: sqlite3.Connection,
    session_id: str,
    items: Iterable[ErrorItem],
    *,
    now: datetime | None = None,
) -> int:
    """Ajoute des erreurs à une session et renvoie le nombre d'erreurs ajoutées.

    Un id d'erreur n'est unique qu'au sein de sa session : « e1 » peut exister dans deux
    sessions. Si le couple (session, id) existe déjà, l'erreur n'est pas réécrite :
    - contenu identique (le correcteur l'a enregistrée pendant l'appel, puis le bilan la
      renvoie) : ignorée sans bruit ;
    - contenu différent (vrai doublon d'id) : la première est conservée et un avertissement
      est journalisé.
    `occurrences` compte les erreurs identiques déjà commises, toutes sessions confondues (+1).
    """
    with conn:
        return _insert_errors(conn, session_id, items, to_iso(_now(now)))


_ERROR_CONTENT = ("original", "correction", "explanation_fr", "category", "severity", "turn_index")


def _insert_errors(
    conn: sqlite3.Connection, session_id: str, items: Iterable[ErrorItem], stamp: str
) -> int:
    """Insère des erreurs dans la transaction en cours (voir add_errors)."""
    added = 0
    for item in items:
        existing = conn.execute(
            "SELECT * FROM errors WHERE session_id = ? AND id = ?", (session_id, item.id)
        ).fetchone()
        if existing is not None:
            new = (item.original, item.correction, item.explanation_fr, item.category.value,
                   item.severity, item.turn_index)
            if tuple(existing[key] for key in _ERROR_CONTENT) != new:
                logger.warning(
                    "Erreur %r déjà enregistrée pour la session %r avec un autre contenu :"
                    " la première est conservée, la nouvelle est ignorée.",
                    item.id,
                    session_id,
                )
            continue
        normalized = normalize_text(item.original)
        previous = conn.execute(
            "SELECT COUNT(*) FROM errors WHERE category = ? AND normalized = ?",
            (item.category.value, normalized),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO errors (id, session_id, category, original, correction,"
            " explanation_fr, severity, turn_index, normalized, occurrences, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item.id,
                session_id,
                item.category.value,
                item.original,
                item.correction,
                item.explanation_fr,
                item.severity,
                item.turn_index,
                normalized,
                previous + 1,
                stamp,
            ),
        )
        added += 1
    return added


def list_errors(conn: sqlite3.Connection, session_id: str) -> list[ErrorItem]:
    """Erreurs d'une session, dans l'ordre des tours de parole."""
    return [
        ErrorItem(
            id=r["id"],
            original=r["original"],
            correction=r["correction"],
            explanation_fr=r["explanation_fr"],
            category=r["category"],
            severity=r["severity"],
            turn_index=r["turn_index"],
        )
        for r in conn.execute(
            "SELECT * FROM errors WHERE session_id = ? ORDER BY turn_index, id", (session_id,)
        )
    ]


def error_category_counts(
    conn: sqlite3.Connection, *, since: str | None = None, limit: int = 5
) -> list[tuple[str, int]]:
    """Catégories d'erreurs les plus fréquentes (hors simples notes `variante_espana`)."""
    query = "SELECT category, COUNT(*) AS n FROM errors WHERE category != 'variante_espana'"
    params: list[Any] = []
    if since is not None:
        query += " AND created_at >= ?"
        params.append(since)
    query += " GROUP BY category ORDER BY n DESC, category LIMIT ?"
    params.append(limit)
    return [(r["category"], r["n"]) for r in conn.execute(query, params)]


def add_vocab(
    conn: sqlite3.Connection,
    items: Iterable[VocabItem],
    *,
    session_id: str | None = None,
    now: datetime | None = None,
) -> int:
    """Ajoute du vocabulaire (un mot déjà connu est ignoré). Renvoie le nombre de mots ajoutés."""
    with conn:
        return _insert_vocab(conn, items, session_id, to_iso(_now(now)))


def _insert_vocab(
    conn: sqlite3.Connection, items: Iterable[VocabItem], session_id: str | None, stamp: str
) -> int:
    """Insère du vocabulaire dans la transaction en cours (voir add_vocab)."""
    before = conn.total_changes
    conn.executemany(
        "INSERT OR IGNORE INTO vocab (word, translation_fr, example, audio_url, session_id,"
        " created_at) VALUES (?, ?, ?, ?, ?, ?)",
        [(v.word, v.translation_fr, v.example, v.audio_url, session_id, stamp) for v in items],
    )
    return conn.total_changes - before


def get_vocab_id(conn: sqlite3.Connection, word: str) -> int | None:
    """Id d'un mot du vocabulaire, ou None."""
    row = conn.execute("SELECT id FROM vocab WHERE word = ?", (word,)).fetchone()
    return row[0] if row else None


# ---------------------------------------------------------------------------
# Révisions (la logique de répétition espacée est dans T06)
# ---------------------------------------------------------------------------


def create_review(
    conn: sqlite3.Connection,
    kind: ReviewKind,
    front: str,
    back: str,
    *,
    hint_fr: str | None = None,
    error_id: str | None = None,
    error_session_id: str | None = None,
    vocab_id: int | None = None,
    card_state: dict[str, Any] | None = None,
    due_at: datetime | None = None,
    now: datetime | None = None,
) -> str:
    """Crée une carte de révision et renvoie son id. Par défaut, elle est due tout de suite.

    Une carte liée à une erreur la désigne par le couple (`error_session_id`, `error_id`),
    l'id d'une erreur n'étant unique qu'au sein de sa session."""
    if (error_id is None) != (error_session_id is None):
        raise ValueError("error_id et error_session_id vont ensemble.")
    moment = _now(now)
    review_id = new_id("r")
    with conn:
        conn.execute(
            "INSERT INTO reviews (id, kind, error_session_id, error_id, vocab_id, front, back,"
            " hint_fr, card_state, due_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                review_id,
                kind,
                error_session_id,
                error_id,
                vocab_id,
                front,
                back,
                hint_fr,
                json.dumps(card_state or {}),
                to_iso(due_at or moment),
                to_iso(moment),
            ),
        )
    return review_id


def get_review(conn: sqlite3.Connection, review_id: str) -> sqlite3.Row | None:
    """Ligne brute d'une carte de révision (card_state est un texte JSON)."""
    return conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()


_REVIEW_SELECT = (
    "SELECT r.*, e.category AS category, COALESCE(e.session_id, v.session_id) AS session_id"
    " FROM reviews r LEFT JOIN errors e"
    " ON e.session_id = r.error_session_id AND e.id = r.error_id"
    " LEFT JOIN vocab v ON v.id = r.vocab_id"
)


def _review_item(row: sqlite3.Row) -> ReviewItem:
    return ReviewItem(
        id=row["id"],
        kind=row["kind"],
        front=row["front"],
        back=row["back"],
        hint_fr=row["hint_fr"],
        category=row["category"],
        due_at=row["due_at"],
        session_id=row["session_id"],
    )


def list_due_reviews(
    conn: sqlite3.Connection, *, now: datetime | None = None, limit: int = 50
) -> list[ReviewItem]:
    """Cartes dues (échéance passée), de la plus en retard à la plus récente."""
    rows = conn.execute(
        f"{_REVIEW_SELECT} WHERE r.due_at <= ? ORDER BY r.due_at, r.id LIMIT ?",
        (to_iso(_now(now)), limit),
    )
    return [_review_item(row) for row in rows]


def count_due_reviews(conn: sqlite3.Connection, *, now: datetime | None = None) -> int:
    """Nombre de cartes dues."""
    return conn.execute(
        "SELECT COUNT(*) FROM reviews WHERE due_at <= ?", (to_iso(_now(now)),)
    ).fetchone()[0]


def record_review_answer(
    conn: sqlite3.Connection,
    review_id: str,
    knew: bool,
    *,
    next_due_at: datetime,
    card_state: dict[str, Any],
    now: datetime | None = None,
) -> None:
    """Enregistre la réponse à une carte, son nouvel état et sa prochaine échéance."""
    with conn:
        conn.execute(
            "UPDATE reviews SET card_state = ?, due_at = ?, last_reviewed_at = ?, last_knew = ?"
            " WHERE id = ?",
            (json.dumps(card_state), to_iso(next_due_at), to_iso(_now(now)), int(knew), review_id),
        )


# ---------------------------------------------------------------------------
# Souvenirs du tuteur
# ---------------------------------------------------------------------------


def add_memory(
    conn: sqlite3.Connection,
    text: str,
    *,
    session_id: str | None = None,
    now: datetime | None = None,
) -> int:
    """Ajoute un souvenir (texte court) et renvoie son id."""
    with conn:
        cursor = conn.execute(
            "INSERT INTO memories (session_id, text, created_at) VALUES (?, ?, ?)",
            (session_id, text.strip(), to_iso(_now(now))),
        )
    return int(cursor.lastrowid)


def recent_memories(conn: sqlite3.Connection, *, limit: int = 5) -> list[str]:
    """Derniers souvenirs, du plus ancien au plus récent (pour {{recuerdos}})."""
    rows = conn.execute(
        "SELECT text FROM memories ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [r[0] for r in reversed(rows)]


# ---------------------------------------------------------------------------
# Scénarios et parcours
# ---------------------------------------------------------------------------


def list_scenarios(conn: sqlite3.Connection) -> list[Scenario]:
    """Tous les scénarios, dans l'ordre du catalogue."""
    return [
        Scenario.model_validate_json(r[0])
        for r in conn.execute("SELECT data_json FROM scenarios ORDER BY position, id")
    ]


def get_scenario(conn: sqlite3.Connection, scenario_id: str) -> Scenario | None:
    """Un scénario, ou None."""
    row = conn.execute("SELECT data_json FROM scenarios WHERE id = ?", (scenario_id,)).fetchone()
    return Scenario.model_validate_json(row[0]) if row else None


def get_skills_tree(conn: sqlite3.Connection) -> list[SkillsTreeLevel]:
    """Parcours complet, niveau par niveau (A1 → C2)."""
    by_level: dict[str, list[SkillNode]] = {level: [] for level in CEFR_LEVELS}
    for row in conn.execute("SELECT * FROM skills_tree ORDER BY level, position, id"):
        by_level.setdefault(row["level"], []).append(
            SkillNode(
                id=row["id"],
                title=row["title"],
                description_fr=row["description_fr"],
                structures=row["structures"],
                state=row["state"],
                mastery=row["mastery"],
            )
        )
    return [SkillsTreeLevel(level=level, skills=nodes) for level, nodes in by_level.items()]


def get_skill_node(conn: sqlite3.Connection, skill_id: str) -> sqlite3.Row | None:
    """Ligne brute d'une compétence du parcours, ou None."""
    return conn.execute("SELECT * FROM skills_tree WHERE id = ?", (skill_id,)).fetchone()


def update_skill_node(
    conn: sqlite3.Connection, skill_id: str, state: SkillNodeState, mastery: float
) -> None:
    """Met à jour l'état et la maîtrise d'une compétence du parcours (T04)."""
    with conn:
        conn.execute(
            "UPDATE skills_tree SET state = ?, mastery = ? WHERE id = ?",
            (state, min(max(mastery, 0.0), 1.0), skill_id),
        )


# ---------------------------------------------------------------------------
# Bulletins de période
# ---------------------------------------------------------------------------


def save_report_card(
    conn: sqlite3.Connection, card: ReportCard, *, now: datetime | None = None
) -> None:
    """Enregistre (ou remplace) un bulletin de période (produit par T04)."""
    with conn:
        conn.execute(
            "INSERT INTO report_cards (id, period, start_date, end_date, data_json, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (id) DO UPDATE SET period = excluded.period,"
            " start_date = excluded.start_date, end_date = excluded.end_date,"
            " data_json = excluded.data_json",
            (
                card.id,
                card.period,
                card.start_date,
                card.end_date,
                card.model_dump_json(),
                to_iso(_now(now)),
            ),
        )


def list_report_cards(conn: sqlite3.Connection, period: Period | None = None) -> list[ReportCard]:
    """Bulletins, du plus récent au plus ancien, éventuellement filtrés par période."""
    query = "SELECT data_json FROM report_cards"
    params: list[Any] = []
    if period is not None:
        query += " WHERE period = ?"
        params.append(period)
    query += " ORDER BY start_date DESC, id"
    return [ReportCard.model_validate_json(r[0]) for r in conn.execute(query, params)]
