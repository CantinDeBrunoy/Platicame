"""Tests des routes REST du contrat d'API, sur une base temporaire (vide ou de démonstration).

Chaque réponse est revalidée avec le modèle Pydantic attendu (clés camelCase, champs inconnus
refusés), pour vérifier le schéma et pas seulement le code HTTP.
"""

import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.api.deps import get_ollama_transport, naive_scheduler
from app.api.main import app
from app.db import repository as repo
from app.db.connection import connect
from app.db.models import (
    AppSettings,
    ModelInfo,
    OnboardingResponse,
    ReportCard,
    ReviewAnswerResponse,
    ReviewItem,
    Scenario,
    SessionStarted,
    SkillsTreeLevel,
    Voice,
)
from app.prompts import PROMPTS_DIR
from app.shared.types import ExamReport, Profile, SessionReport


def validate(model, payload):
    """Valide une réponse JSON avec un modèle ou un type (list[...])."""
    return TypeAdapter(model).validate_python(payload)


# ---------------------------------------------------------------------------
# Couverture du contrat
# ---------------------------------------------------------------------------


def contract_endpoints() -> list[tuple[str, str]]:
    """(méthode, route) du tableau « Endpoints REST » de 01_gpt_interface.md, hors /api/offer."""
    text = (PROMPTS_DIR / "01_gpt_interface.md").read_text(encoding="utf-8")
    endpoints = []
    for methods, routes in re.findall(r"^\| ([A-Z /]+) \| (`.*`) \|", text, flags=re.MULTILINE):
        for route in re.findall(r"/api/[\w/:-]+", routes):
            if route == "/api/offer":
                continue
            path = re.sub(r":(\w+)", r"{\1}", route)
            for method in methods.split("/"):
                endpoints.append((method.strip(), path))
    return endpoints


def test_every_contract_endpoint_is_mounted() -> None:
    endpoints = contract_endpoints()
    assert len(endpoints) == 17  # 18 lignes du tableau, moins /api/offer
    # Le schéma OpenAPI (celui de /docs) liste les routes, y compris celles des routeurs inclus.
    mounted = {
        (method.upper(), re.sub(r"\{\w+\}", "{}", path))
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    for method, path in endpoints:
        assert (method, re.sub(r"\{\w+\}", "{}", path)) in mounted, f"{method} {path} manquant"


def test_docs_lists_all_routes(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    for _, path in contract_endpoints():
        assert re.sub(r"\{\w+\}", "{x}", path) in {
            re.sub(r"\{\w+\}", "{x}", p) for p in paths
        }


def test_database_is_created_on_startup(client: TestClient, db_path: Path) -> None:
    assert db_path.exists()


def test_requests_do_not_rerun_migrations(client: TestClient, monkeypatch) -> None:
    import app.db.connection as connection

    calls = []
    monkeypatch.setattr(connection, "migrate", lambda conn: calls.append(1))
    monkeypatch.setattr(connection, "ensure_catalog", lambda conn: calls.append(1))
    for route in ("/api/profile", "/api/scenarios", "/api/settings"):
        assert client.get(route).status_code == 200
    assert calls == []


# ---------------------------------------------------------------------------
# Profil et onboarding
# ---------------------------------------------------------------------------


def test_profile_on_empty_database(client: TestClient) -> None:
    response = client.get("/api/profile")
    assert response.status_code == 200
    profile = validate(Profile, response.json())
    assert profile.name == ""
    assert profile.global_level == "A1.1"
    assert profile.placement_done is False
    assert len(profile.skills) == 6
    assert response.json()["dailyMission"] is None  # clé présente, valeur null
    assert profile.next_exam.target_level == "A2"


def test_onboarding_then_profile_and_settings(client: TestClient) -> None:
    body = {"name": "Camille", "accent": "mexico", "voice": "es-MX-female-1",
            "goal": "travel", "dailyMinutes": 30}
    response = client.put("/api/profile/onboarding", json=body)
    assert response.status_code == 200
    assert validate(OnboardingResponse, response.json()).name == "Camille"
    assert client.get("/api/profile").json()["name"] == "Camille"
    settings = client.get("/api/settings").json()
    assert settings["accent"] == "mexico"
    assert settings["voice"] == "es-MX-female-1"


def test_onboarding_rejects_bad_body(client: TestClient) -> None:
    response = client.put("/api/profile/onboarding", json={"name": "", "dailyMinutes": 45})
    assert response.status_code == 422


def test_profile_on_demo_database(seeded_client: TestClient) -> None:
    profile = validate(Profile, seeded_client.get("/api/profile").json())
    assert profile.name == "Camille"
    assert profile.global_level == "B1.1"
    assert profile.placement_done is True
    assert profile.xp > 0
    assert profile.streak_days >= 1
    assert profile.due_reviews > 0
    assert profile.daily_mission is not None
    assert profile.next_exam.target_level == "B2"
    assert all(0 < s.grade20 <= 20 for s in profile.skills)


# ---------------------------------------------------------------------------
# Sessions, examens, bulletins
# ---------------------------------------------------------------------------


def test_sessions_list_and_detail(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/sessions", params={"limit": 5})
    assert response.status_code == 200
    sessions = validate(list[SessionReport], response.json())
    assert len(sessions) == 5
    dates = [s.date for s in sessions]
    assert dates == sorted(dates, reverse=True)
    assert all(s.transcript == [] for s in sessions)  # version résumée

    next_page = validate(
        list[SessionReport], seeded_client.get("/api/sessions?limit=5&offset=5").json()
    )
    assert {s.session_id for s in next_page}.isdisjoint({s.session_id for s in sessions})

    detail = seeded_client.get(f"/api/sessions/{sessions[0].session_id}")
    assert detail.status_code == 200
    report = validate(SessionReport, detail.json())
    assert report.transcript and report.all_errors


def test_sessions_filter_and_bounds(seeded_client: TestClient) -> None:
    roleplays = validate(
        list[SessionReport], seeded_client.get("/api/sessions?mode=roleplay").json()
    )
    assert roleplays and all(s.mode == "roleplay" for s in roleplays)
    assert seeded_client.get("/api/sessions?limit=0").status_code == 422
    assert seeded_client.get("/api/sessions?offset=-1").status_code == 422


def test_session_optional_mission_is_omitted(seeded_client: TestClient) -> None:
    sessions = seeded_client.get("/api/sessions?limit=50").json()
    without = [s for s in sessions if "mission" not in s]
    with_mission = [s for s in sessions if "mission" in s]
    assert without and with_mission
    assert all(s["mission"] is not None for s in with_mission)


def test_session_not_found(client: TestClient) -> None:
    assert client.get("/api/sessions/inconnue").status_code == 404


def test_session_without_report_is_404(client: TestClient) -> None:
    session_id = client.post("/api/call/start", json={"mode": "free"}).json()["sessionId"]
    response = client.get(f"/api/sessions/{session_id}")
    assert response.status_code == 404
    assert "pas encore" in response.json()["detail"]


def test_exams(seeded_client: TestClient) -> None:
    exams = validate(list[ExamReport], seeded_client.get("/api/exams").json())
    assert len(exams) == 1
    assert exams[0].exam_type == "placement"
    assert len(exams[0].sections) == 5
    detail = validate(ExamReport, seeded_client.get(f"/api/exams/{exams[0].session_id}").json())
    assert detail.result_level == "B1.1"
    assert seeded_client.get("/api/exams/inconnu").status_code == 404


def test_exam_appears_in_sessions_as_session_report(seeded_client: TestClient) -> None:
    exams = validate(list[SessionReport], seeded_client.get("/api/sessions?mode=exam").json())
    assert len(exams) == 1
    assert "examType" not in seeded_client.get(f"/api/sessions/{exams[0].session_id}").json()


def test_report_cards(seeded_client: TestClient) -> None:
    cards = validate(list[ReportCard], seeded_client.get("/api/report-cards").json())
    assert len(cards) == 3
    weeks = validate(list[ReportCard], seeded_client.get("/api/report-cards?period=week").json())
    assert len(weeks) == 2 and all(c.period == "week" for c in weeks)
    months = validate(
        list[ReportCard], seeded_client.get("/api/report-cards?period=month").json()
    )
    assert len(months) == 1
    assert seeded_client.get("/api/report-cards?period=year").status_code == 422


def test_report_cards_empty(client: TestClient) -> None:
    assert client.get("/api/report-cards").json() == []


# ---------------------------------------------------------------------------
# Démarrage d'un appel ou d'un examen
# ---------------------------------------------------------------------------


def test_call_start_creates_session(client: TestClient, db_path: Path) -> None:
    response = client.post(
        "/api/call/start", json={"mode": "roleplay", "scenarioId": "taxi-bogota"}
    )
    assert response.status_code == 200
    started = validate(SessionStarted, response.json())
    conn = connect(db_path)
    try:
        row = repo.get_session(conn, started.session_id)
    finally:
        conn.close()
    assert row["mode"] == "roleplay"
    assert row["scenario_id"] == "taxi-bogota"
    assert row["status"] == "started"


def test_call_start_with_skill_and_reviews(seeded_client: TestClient) -> None:
    review_id = seeded_client.get("/api/reviews/due").json()[0]["id"]
    response = seeded_client.post(
        "/api/call/start",
        json={"mode": "review", "skillId": "b1-opinion", "reviewIds": [review_id]},
    )
    assert response.status_code == 200


def test_call_start_rejects_unknown_references(client: TestClient) -> None:
    assert client.post("/api/call/start", json={"mode": "free", "scenarioId": "x"}).status_code \
        == 404
    assert client.post("/api/call/start", json={"mode": "free", "skillId": "x"}).status_code \
        == 404
    assert client.post("/api/call/start", json={"mode": "free", "reviewIds": ["x"]}).status_code \
        == 404
    assert client.post("/api/call/start", json={"mode": "exam"}).status_code == 422


def test_exam_start_creates_session(client: TestClient, db_path: Path) -> None:
    response = client.post("/api/exam/start", json={"examType": "placement"})
    assert response.status_code == 200
    session_id = validate(SessionStarted, response.json()).session_id
    conn = connect(db_path)
    try:
        row = repo.get_session(conn, session_id)
    finally:
        conn.close()
    assert row["mode"] == "exam"
    assert row["exam_type"] == "placement"
    assert client.post("/api/exam/start", json={"examType": "final"}).status_code == 422


# ---------------------------------------------------------------------------
# Parcours, révisions, scénarios
# ---------------------------------------------------------------------------


def test_skills_tree(client: TestClient) -> None:
    tree = validate(list[SkillsTreeLevel], client.get("/api/skills-tree").json())
    assert [level.level for level in tree] == ["A1", "A2", "B1", "B2", "C1", "C2"]
    assert all(level.skills for level in tree)
    assert {n.state for level in tree for n in level.skills} == {"locked"}


def test_skills_tree_demo_states(seeded_client: TestClient) -> None:
    tree = validate(list[SkillsTreeLevel], seeded_client.get("/api/skills-tree").json())
    states = {level.level: {n.state for n in level.skills} for level in tree}
    assert states["A1"] == {"validated"}
    assert "in_progress" in states["B1"]


def test_reviews_due_and_answer(seeded_client: TestClient) -> None:
    due = validate(list[ReviewItem], seeded_client.get("/api/reviews/due").json())
    assert due
    assert {item.kind for item in due} == {"error", "vocab"}
    first = due[0]

    response = seeded_client.post(f"/api/reviews/{first.id}/answer", json={"knew": True})
    assert response.status_code == 200
    answer = validate(ReviewAnswerResponse, response.json())
    assert answer.knew is True
    assert answer.next_due_at > repo.to_iso(repo.utcnow())

    remaining = validate(list[ReviewItem], seeded_client.get("/api/reviews/due").json())
    assert first.id not in {item.id for item in remaining}


def test_review_answer_errors(seeded_client: TestClient) -> None:
    assert seeded_client.post("/api/reviews/x/answer", json={"knew": True}).status_code == 404
    review_id = seeded_client.get("/api/reviews/due").json()[0]["id"]
    assert seeded_client.post(f"/api/reviews/{review_id}/answer", json={}).status_code == 422


def test_reviews_due_empty(client: TestClient) -> None:
    assert client.get("/api/reviews/due").json() == []


def test_naive_scheduler() -> None:
    now = repo.utcnow()
    knew = naive_scheduler({}, True, now)
    assert knew.card_state["reps"] == 1 and knew.next_due_at > now
    again = naive_scheduler(knew.card_state, True, now)
    assert again.card_state["interval_days"] == 2
    forgot = naive_scheduler(again.card_state, False, now)
    assert forgot.card_state["lapses"] == 1
    assert forgot.next_due_at < knew.next_due_at


def test_scenarios(client: TestClient) -> None:
    scenarios = validate(list[Scenario], client.get("/api/scenarios").json())
    assert len(scenarios) >= 6
    countries = {s.country for s in scenarios}
    assert {"Mexique", "Colombie", "Argentine", "Chili", "Pérou"} <= countries
    assert "España" not in countries and "Espagne" not in countries


# ---------------------------------------------------------------------------
# Paramètres, voix, modèles
# ---------------------------------------------------------------------------


def test_settings_defaults_and_partial_update(client: TestClient) -> None:
    defaults = validate(AppSettings, client.get("/api/settings").json())
    assert defaults == AppSettings()

    response = client.put("/api/settings", json={"patienceSec": 2.5, "llmModel": "gemma3:12b"})
    assert response.status_code == 200
    updated = validate(AppSettings, response.json())
    assert updated.patience_sec == 2.5
    assert updated.llm_model == "gemma3:12b"
    assert updated.voice == defaults.voice  # inchangé

    again = validate(AppSettings, client.put("/api/settings", json={"llmModel": None}).json())
    assert again.llm_model is None
    assert again.patience_sec == 2.5
    assert validate(AppSettings, client.get("/api/settings").json()) == again


def test_settings_rejects_out_of_range(client: TestClient) -> None:
    assert client.put("/api/settings", json={"patienceSec": 5}).status_code == 422
    assert client.put("/api/settings", json={"unknownField": 1}).status_code == 422


def test_voices(client: TestClient) -> None:
    voices = validate(list[Voice], client.get("/api/voices").json())
    assert voices
    assert len({v.id for v in voices}) == len(voices)


def test_scenario_voices_exist(client: TestClient) -> None:
    voice_ids = {v["id"] for v in client.get("/api/voices").json()}
    for scenario in client.get("/api/scenarios").json():
        assert scenario["character"]["voice"] in voice_ids


@pytest.fixture
def ollama_tags() -> dict:
    return {
        "models": [
            {"name": "gemma3:12b", "size": 8_100_000_000,
             "details": {"parameter_size": "12.2B", "family": "gemma3"}},
            {"name": "qwen3:14b", "size": 9_300_000_000,
             "details": {"parameter_size": "14.8B", "family": "qwen3"}},
        ]
    }


def test_models_from_ollama(client: TestClient, ollama_tags: dict) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json=ollama_tags)

    app.dependency_overrides[get_ollama_transport] = lambda: httpx.MockTransport(handler)
    response = client.get("/api/models")
    assert response.status_code == 200
    models = validate(list[ModelInfo], response.json())
    assert [m.name for m in models] == ["gemma3:12b", "qwen3:14b"]
    assert response.json()[0]["parameterSize"] == "12.2B"


def test_models_when_ollama_is_down(client: TestClient) -> None:
    response = client.get("/api/models")  # transport par défaut des tests : injoignable
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(500, text="boom"),
        httpx.Response(200, text="pas du json"),
        httpx.Response(200, json={"models": [{"size": 1}]}),
        httpx.Response(200, json=["inattendu"]),
    ],
)
def test_models_bad_ollama_reply(client: TestClient, reply: httpx.Response) -> None:
    app.dependency_overrides[get_ollama_transport] = lambda: httpx.MockTransport(
        lambda request: reply
    )
    response = client.get("/api/models")
    assert response.status_code == 200
    assert response.json() == []


def test_optional_fields_are_omitted_when_none(client: TestClient) -> None:
    voice = client.get("/api/voices").json()[0]
    assert "sampleUrl" not in voice
    assert validate(Voice, voice).sample_url is None
