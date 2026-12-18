"""Vérifie le jeu de test de l'évaluateur (evals/evaluador/*.json) sans appeler de modèle."""

import importlib.util
import json
from pathlib import Path

import pytest

from app.grading.evaluator import build_messages
from app.grading.scoring import SKILLS

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "evals" / "evaluador"
FILES = sorted(DATA_DIR.glob("*.json"))


def load_runner():
    spec = importlib.util.spec_from_file_location("run_evaluador", ROOT / "evals/run_evaluador.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dataset_has_the_six_required_cases() -> None:
    assert {f.stem for f in FILES} >= {
        "a2_debil",
        "a2_plus",
        "b1",
        "b1_plus_espana",
        "b2",
        "examen_placement",
        "control_a2_debil",
        "control_b2",
    }


def test_control_set_is_marked() -> None:
    sets = {f.stem: json.loads(f.read_text("utf-8")).get("conjunto", "ajuste") for f in FILES}
    assert sets["control_a2_debil"] == sets["control_b2"] == "control"
    assert sets["b1"] == "ajuste"


def test_unseen_set_is_marked() -> None:
    sets = {f.stem: json.loads(f.read_text("utf-8")).get("conjunto", "ajuste") for f in FILES}
    unseen = {"inedito_b1_ayuda", "inedito_a2_plus_repite", "inedito_a2_debil"}
    assert {name for name, s in sets.items() if s == "inedito"} == unseen


def test_summarize_by_set() -> None:
    results = [
        {"set": "ajuste", "within": 17, "total": 18, "max_spread": 1.0},
        {"set": "control", "within": 9, "total": 18, "max_spread": 2.5},
    ]
    by_set = load_runner().summarize_by_set(results)
    assert by_set["ajuste"]["accuracy"] == 0.944
    assert by_set["control"] == {"within": 9, "total": 18, "accuracy": 0.5, "max_spread": 2.5}


@pytest.mark.parametrize("path", FILES, ids=[f.stem for f in FILES])
def test_case_is_valid_and_renders(path: Path) -> None:
    doc, ctx = load_runner().load_case(path)
    assert set(doc["notas_referencia"]) == set(SKILLS)
    assert doc["tolerancia"] <= 2
    assert ctx.metrics.palabras_usuario >= 40
    for error in ctx.errors:
        line = ctx.transcript[error.turn_index]
        assert line.speaker == "user" and error.original in line.text
    system = build_messages(ctx)[0]["content"]
    assert "{{" not in system
    if ctx.is_exam:
        assert set(ctx.sections) == {"charla", "comprension", "gramatica", "rol", "opinion"}
        assert ctx.metrics.aciertos_comprension == "2/3"


def test_dataset_files_are_up_to_date_with_the_builder(tmp_path: Path, monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location("build", DATA_DIR / "build_dataset.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    monkeypatch.setattr(build, "OUT_DIR", tmp_path)
    for generated in build.build():
        committed = DATA_DIR / generated.name
        assert json.loads(generated.read_text("utf-8")) == json.loads(committed.read_text("utf-8"))
