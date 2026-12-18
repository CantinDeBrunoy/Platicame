"""Programme d'apprentissage (T13) : unités, jeux de rôle, missions, et choix de l'appel.

Données : `data/curriculum/*.json` (un fichier par sous-niveau, A1.1 → B2.2), décrites dans
docs/PROGRAMME.md. Usage type :

    curriculum = load_curriculum()                    # lève CurriculumError si invalide
    state = store.load_state(conn, cefr_level="A1", review_cards=cartes)
    plan = plan_next_call(state, now)                 # ou avec CallChoice(unit_id=...)
    # plan.tutor_mode, plan.repasos, plan.mision, plan.tutor_extra → prompt du tuteur
    update = record_call(state, plan, grade20, now, mission_done=...)
    store.save_update(conn, update)
"""

from app.curriculum.models import Curriculum, Mission, Roleplay, Unit, VocabEntry
from app.curriculum.planner import (
    CallChoice,
    CallPlan,
    CallUpdate,
    apply_placement,
    current_unit,
    exam_ready,
    plan_next_call,
    record_call,
    unit_mastery,
)
from app.curriculum.state import CallKind, CallRecord, LearnerState, UnitCard, UnitProgress
from app.curriculum.validation import CurriculumError, load_curriculum, validate

__all__ = [
    "CallChoice",
    "CallKind",
    "CallPlan",
    "CallRecord",
    "CallUpdate",
    "Curriculum",
    "CurriculumError",
    "LearnerState",
    "Mission",
    "Roleplay",
    "Unit",
    "UnitCard",
    "UnitProgress",
    "VocabEntry",
    "apply_placement",
    "current_unit",
    "exam_ready",
    "load_curriculum",
    "plan_next_call",
    "record_call",
    "unit_mastery",
    "validate",
]
