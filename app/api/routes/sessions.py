"""Sessions (appels), examens, bulletins de période, démarrage d'un appel ou d'un examen."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import DbDep
from app.db import repository as repo
from app.db.models import (
    CallStartRequest,
    ExamStartRequest,
    Period,
    ReportCard,
    SessionStarted,
)
from app.shared.types import ExamReport, SessionMode, SessionReport

router = APIRouter(prefix="/api", tags=["sessions"])


@router.get("/sessions", response_model=list[SessionReport])
def read_sessions(
    db: DbDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    mode: SessionMode | None = None,
) -> list[SessionReport]:
    """Bilans des sessions, du plus récent au plus ancien, en version résumée (sans
    transcription ni liste complète des erreurs). Les sessions sans bilan sont exclues."""
    return repo.list_session_reports(db, limit=limit, offset=offset, mode=mode)


@router.get("/sessions/{session_id}", response_model=SessionReport)
def read_session(session_id: str, db: DbDep) -> SessionReport:
    """Bilan complet d'une session."""
    report = repo.get_session_report(db, session_id)
    if report is None:
        detail = (
            "Bilan pas encore prêt."
            if repo.get_session(db, session_id) is not None
            else "Session inconnue."
        )
        raise HTTPException(status_code=404, detail=detail)
    return report


@router.get("/exams", response_model=list[ExamReport])
def read_exams(db: DbDep) -> list[ExamReport]:
    """Bulletins d'examen (examen de départ et examens de passage)."""
    return repo.list_exam_reports(db)


@router.get("/exams/{exam_id}", response_model=ExamReport)
def read_exam(exam_id: str, db: DbDep) -> ExamReport:
    """Bulletin d'un examen."""
    report = repo.get_exam_report(db, exam_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Examen inconnu.")
    return report


@router.get("/report-cards", response_model=list[ReportCard])
def read_report_cards(db: DbDep, period: Period | None = None) -> list[ReportCard]:
    """Bulletins de période (semaine ou mois), du plus récent au plus ancien."""
    return repo.list_report_cards(db, period)


@router.post("/call/start", response_model=SessionStarted)
def start_call(body: CallStartRequest, db: DbDep) -> SessionStarted:
    """Crée la session d'un appel en base et renvoie son id. Ne lance rien d'autre : la
    connexion vocale passe ensuite par POST /api/offer (T05)."""
    if body.scenario_id is not None and repo.get_scenario(db, body.scenario_id) is None:
        raise HTTPException(status_code=404, detail="Scénario inconnu.")
    if body.skill_id is not None and repo.get_skill_node(db, body.skill_id) is None:
        raise HTTPException(status_code=404, detail="Compétence inconnue.")
    missing = [r for r in body.review_ids or [] if repo.get_review(db, r) is None]
    if missing:
        raise HTTPException(status_code=404, detail=f"Révisions inconnues : {missing}")
    session_id = repo.create_session(
        db,
        body.mode,
        scenario_id=body.scenario_id,
        skill_id=body.skill_id,
        review_ids=body.review_ids,
    )
    return SessionStarted(session_id=session_id)


@router.post("/exam/start", response_model=SessionStarted)
def start_exam(body: ExamStartRequest, db: DbDep) -> SessionStarted:
    """Crée la session d'un examen en base et renvoie son id (sans rien lancer d'autre)."""
    session_id = repo.create_session(db, "exam", exam_type=body.exam_type)
    return SessionStarted(session_id=session_id)
