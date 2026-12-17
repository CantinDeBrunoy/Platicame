"""Tests des types partagés : camelCase, aller-retour JSON, LiveEvent, catégories."""

import json
import re
import typing

import pytest
from pydantic import ValidationError

from app.prompts import load_block
from app.shared.types import (
    CallEndedEvent,
    ClientEventAdapter,
    CorrectionEvent,
    CorrectorOutput,
    ErrorCategory,
    ErrorItem,
    EvaluatorOutput,
    ExamReport,
    ExamSectionEvent,
    HangUpEvent,
    HelpRequestEvent,
    LatencyEvent,
    LiveEventAdapter,
    Profile,
    SessionReport,
    SkillId,
    StateEvent,
    ToggleSubtitlesEvent,
    TranscriptEvent,
    VocabItem,
)

SKILLS = ["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"]


def skill_scores() -> list[dict]:
    return [{"skill": s, "grade20": 12.5, "level": "B1", "trend": "flat"} for s in SKILLS]


ERROR_JSON = {
    "id": "e1",
    "original": "yo soy muy cansado",
    "correction": "estaba muy cansado",
    "explanationFr": "Fatigue = état passager, donc estar.",
    "category": "ser_estar",
    "severity": 2,
    "turnIndex": 3,
}

PROFILE_JSON = {
    "name": "Léa",
    "globalLevel": "B1.1",
    "progressToNext": 0.4,
    "skills": skill_scores(),
    "streakDays": 5,
    "xp": 1200,
    "placementDone": True,
    "dueReviews": 7,
    "dailyMission": None,
    "nextExam": {
        "targetLevel": "B2",
        "unlocked": False,
        "conditions": [{"label": "Moyenne ≥ 14/20 sur 5 appels", "met": False}],
    },
}

SESSION_JSON = {
    "sessionId": "s1",
    "date": "2026-12-17T10:00:00Z",
    "mode": "free",
    "durationSec": 600,
    "targetLevel": "B1.1",
    "grade20": 12.5,
    "skills": skill_scores(),
    "teacherCommentFr": "Bon appel.",
    "topErrors": [ERROR_JSON],
    "allErrors": [ERROR_JSON],
    "newVocab": [{"word": "platicar", "translationFr": "discuter", "example": "¿Platicamos?"}],
    "transcript": [
        {"speaker": "teacher", "text": "¿Qué tal?", "errorIds": []},
        {"speaker": "user", "text": "Ayer yo soy muy cansado.", "errorIds": ["e1"]},
    ],
    "xpGained": 50,
    "mission": {"text": "Usa el subjuntivo tres veces", "done": True},
}

EXAM_JSON = {
    **SESSION_JSON,
    "mode": "exam",
    "examType": "placement",
    "resultLevel": "B1.2",
    "sections": [{"id": "charla", "grade20": 13, "commentFr": "Bonne aisance."}],
    "strengthsFr": ["Passé bien maîtrisé"],
    "weaknessesFr": ["Subjonctif"],
    "studyPlanFr": ["Revoir le subjonctif"],
}


def test_profile_round_trip_keeps_camel_case() -> None:
    profile = Profile.model_validate(PROFILE_JSON)
    assert profile.global_level == "B1.1"
    assert profile.daily_mission is None
    dumped = json.loads(profile.model_dump_json())
    assert dumped == PROFILE_JSON  # mêmes clés camelCase, dailyMission présent à null
    assert Profile.model_validate_json(profile.model_dump_json()) == profile


def test_session_report_round_trip() -> None:
    report = SessionReport.model_validate(SESSION_JSON)
    assert report.top_errors[0].explanation_fr.startswith("Fatigue")
    assert json.loads(report.model_dump_json()) == SESSION_JSON


def test_exam_report_round_trip_and_optional_fields_omitted() -> None:
    report = ExamReport.model_validate(EXAM_JSON)
    dumped = json.loads(report.model_dump_json())
    # `passed?` et `audioUrl?` sont absents du JSON quand ils ne sont pas renseignés.
    assert "passed" not in dumped
    assert "audioUrl" not in dumped["newVocab"][0]
    assert dumped == EXAM_JSON
    with_passed = ExamReport.model_validate({**EXAM_JSON, "examType": "level_up", "passed": True})
    assert json.loads(with_passed.model_dump_json())["passed"] is True


def test_models_accept_python_names_and_dump_camel_case() -> None:
    vocab = VocabItem(word="chévere", translation_fr="génial", example="¡Qué chévere!")
    assert vocab.model_dump() == {
        "word": "chévere",
        "translationFr": "génial",
        "example": "¡Qué chévere!",
    }
    vocab = VocabItem(word="a", translation_fr="b", example="c", audio_url="/audio/a.wav")
    assert vocab.model_dump()["audioUrl"] == "/audio/a.wav"


@pytest.mark.parametrize("bad_level", ["B3.1", "B1", "B1.3", "b1.1"])
def test_sub_level_is_validated(bad_level: str) -> None:
    with pytest.raises(ValidationError):
        Profile.model_validate({**PROFILE_JSON, "globalLevel": bad_level})


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Profile.model_validate({**PROFILE_JSON, "unexpected": 1})


@pytest.mark.parametrize(
    ("payload", "expected_cls"),
    [
        ({"type": "state", "value": "waiting_patiently"}, StateEvent),
        (
            {
                "type": "transcript",
                "speaker": "user",
                "text": "Hola",
                "final": False,
                "turnIndex": 0,
            },
            TranscriptEvent,
        ),
        ({"type": "correction", "error": ERROR_JSON}, CorrectionEvent),
        ({"type": "exam_section", "section": "comprension", "remainingSec": 240}, ExamSectionEvent),
        ({"type": "latency", "ms": 640}, LatencyEvent),
        ({"type": "call_ended", "sessionId": "s1", "reportReady": True}, CallEndedEvent),
    ],
)
def test_live_event_variants(payload: dict, expected_cls: type) -> None:
    event = LiveEventAdapter.validate_python(payload)
    assert isinstance(event, expected_cls)
    again = LiveEventAdapter.validate_json(LiveEventAdapter.dump_json(event))
    assert again == event
    assert json.loads(LiveEventAdapter.dump_json(event))["type"] == payload["type"]


def test_live_event_rejects_unknown_type_and_bad_payload() -> None:
    with pytest.raises(ValidationError):
        LiveEventAdapter.validate_python({"type": "unknown"})
    with pytest.raises(ValidationError):
        LiveEventAdapter.validate_python({"type": "state", "value": "sleeping"})


def test_live_event_built_in_python_has_type() -> None:
    event = StateEvent(value="speaking")
    assert event.model_dump() == {"type": "state", "value": "speaking"}


@pytest.mark.parametrize(
    ("payload", "expected_cls"),
    [
        ({"type": "help_request"}, HelpRequestEvent),
        ({"type": "toggle_subtitles", "value": False}, ToggleSubtitlesEvent),
        ({"type": "hang_up"}, HangUpEvent),
    ],
)
def test_client_events(payload: dict, expected_cls: type) -> None:
    event = ClientEventAdapter.validate_python(payload)
    assert isinstance(event, expected_cls)
    assert json.loads(ClientEventAdapter.dump_json(event)) == payload


def test_unknown_category_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ErrorItem.model_validate({**ERROR_JSON, "category": "ortografia"})
    bad = {
        "errors": [
            {
                "original": "x",
                "correction": "y",
                "explanationFr": "z",
                "category": "ortografia",
                "severity": 1,
                "beyondLevel": False,
            }
        ],
        "goodPoints": [],
    }
    with pytest.raises(ValidationError):
        CorrectorOutput.model_validate(bad)


# --- Correspondance avec les fichiers de prompts ------------------------------------------


def corrector_schema() -> dict:
    return json.loads(load_block("05_corrector.md", "Schéma JSON de sortie"))


def evaluator_schema() -> dict:
    return json.loads(load_block("03_evaluador.md", "Schéma JSON de sortie"))


def test_error_category_matches_corrector_schema_exactly() -> None:
    enum = corrector_schema()["properties"]["errors"]["items"]["properties"]["category"]["enum"]
    assert [c.value for c in ErrorCategory] == enum
    assert len(enum) == 21
    assert "variante_espana" in enum


def test_error_category_matches_corrector_table_and_rule() -> None:
    from app.prompts import PROMPTS_DIR

    text = (PROMPTS_DIR / "05_corrector.md").read_text(encoding="utf-8")
    table_codes = re.findall(r"^\| `([a-z_]+)` \|", text, flags=re.MULTILINE)
    assert table_codes == [c.value for c in ErrorCategory]
    prompt = load_block("05_corrector.md", "Prompt système")
    rule = re.search(r"uno de estos códigos exactos: (.+?)\.\n", prompt)
    assert rule is not None
    assert [c.strip() for c in rule.group(1).split(",")] == [c.value for c in ErrorCategory]


def test_corrector_output_matches_schema_fields() -> None:
    item = corrector_schema()["properties"]["errors"]["items"]
    assert set(item["properties"]) == set(
        CorrectorOutput.model_fields["errors"].annotation.__args__[0].model_fields
    )
    assert set(corrector_schema()["properties"]) == set(CorrectorOutput.model_fields)


def test_corrector_output_validates_prompt_example() -> None:
    example = CorrectorOutput.model_validate_json(load_block("05_corrector.md", "Exemple"))
    assert [e.category for e in example.errors] == [
        ErrorCategory.SER_ESTAR,
        ErrorCategory.SUBJUNTIVO,
    ]
    assert example.errors[0].beyondLevel is False


def test_corrector_output_limits() -> None:
    err = {
        "original": "x",
        "correction": "y",
        "explanationFr": "z",
        "category": "otro",
        "severity": 1,
        "beyondLevel": False,
    }
    with pytest.raises(ValidationError):
        CorrectorOutput.model_validate({"errors": [err] * 6, "goodPoints": []})
    with pytest.raises(ValidationError):
        CorrectorOutput.model_validate({"errors": [], "goodPoints": ["a", "b", "c"]})


def test_evaluator_output_matches_schema_fields() -> None:
    schema = evaluator_schema()
    assert set(schema["properties"]) == set(EvaluatorOutput.model_fields)
    required = {n for n, f in EvaluatorOutput.model_fields.items() if f.is_required()}
    assert required == set(schema["required"])
    skill_enum = schema["properties"]["competencias"]["items"]["properties"]["skill"]["enum"]
    assert skill_enum == list(typing.get_args(SkillId))


def evaluator_json(**overrides) -> dict:
    data = {
        "competencias": [
            {
                "skill": s,
                "nota20": 12.5,
                "nivel": "B1.1",
                "justificacion": "…",
                "datos_insuficientes": False,
            }
            for s in SKILLS
        ],
        "comentario_fr": "Bon appel.",
        "top_errores": ["e1"],
        "vocabulario_nuevo": [{"palabra": "platicar", "traduccion_fr": "discuter", "ejemplo": "…"}],
        "mision_cumplida": None,
    }
    data.update(overrides)
    return data


def test_evaluator_output_conversation_and_exam() -> None:
    out = EvaluatorOutput.model_validate(evaluator_json())
    assert out.secciones is None
    exam = EvaluatorOutput.model_validate(
        evaluator_json(
            secciones=[{"id": "gramatica", "nota20": 11, "comentario_fr": "…"}],
            techo_gramatical="B2.1",
            puntos_fuertes_fr=["a"],
            puntos_debiles_fr=["b"],
            plan_estudio_fr=["c"],
        )
    )
    assert exam.secciones is not None and exam.secciones[0].id == "gramatica"


def test_evaluator_output_rejects_wrong_competencias() -> None:
    data = evaluator_json()
    with pytest.raises(ValidationError):
        EvaluatorOutput.model_validate({**data, "competencias": data["competencias"][:5]})
    bad = data["competencias"][0] | {"nota20": 21}
    with pytest.raises(ValidationError):
        EvaluatorOutput.model_validate({**data, "competencias": [bad, *data["competencias"][1:]]})
    data_without_mission = {k: v for k, v in data.items() if k != "mision_cumplida"}
    with pytest.raises(ValidationError):
        EvaluatorOutput.model_validate(data_without_mission)
