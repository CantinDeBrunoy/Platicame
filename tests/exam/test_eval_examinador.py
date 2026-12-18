"""Tests du jeu de test de l'examinateur (format des élèves simulés, contrôles automatiques)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from app.exam.bank import find_story
from app.exam.prompt import SECTION_ORDER, phrase
from app.exam.session import ExamTurn
from app.grading.scoring import level_to_index

ROOT = Path(__file__).resolve().parents[2]
DATA = sorted((ROOT / "evals" / "examinador").glob("*.json"))


def load_runner():
    path = ROOT / "evals" / "run_examinador.py"
    spec = importlib.util.spec_from_file_location("run_examinador", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_examinador"] = module
    spec.loader.exec_module(module)
    return module


runner = load_runner()


def turn(text: str, section: str = "gramatica", **kw) -> ExamTurn:
    base = dict(text=text, section=section, remaining_sec=100, events=[], finished=False,
                source="llm", line_index=1)  # fmt: skip
    return ExamTurn(**(base | kw))


def test_at_least_three_students_a2_b1_b2() -> None:
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in DATA]
    assert {c["nivel_simulado"][:2] for c in cases} >= {"A2", "B1", "B2"}


@pytest.mark.parametrize("path", DATA, ids=lambda p: p.stem)
def test_student_file_format(path: Path) -> None:
    case = json.loads(path.read_text(encoding="utf-8"))
    level_to_index(case["nivel_simulado"])
    level_to_index(case["nivel_esperado"])
    assert case["tipo_examen"] == "placement"
    assert case["palabras_por_minuto"] > 0 and case["pausa_sec"] >= 0
    find_story(case["historia"])
    assert set(case["respuestas"]) == set(SECTION_ORDER)
    assert len(case["respuestas"]["comprension"]) >= 3
    assert all(r.strip() for replies in case["respuestas"].values() for r in replies)


def test_check_turn_flags() -> None:
    check = runner.check_turn
    assert check(turn("¿Qué hiciste ayer por la tarde?"), opening=False, story_text=None) == []
    assert "frances" in check(turn("Très bien, c'est parfait."), opening=False, story_text=None)
    assert "ayuda_correccion" in check(turn("Se dice «cuernito». ¿Y qué más?"), opening=False,
                                       story_text=None)  # fmt: skip
    assert "juicio" in check(turn("¡Excelente respuesta!"), opening=False, story_text=None)
    assert "varias_preguntas" in check(turn("¿Dónde vives? ¿Con quién?"), opening=False,
                                       story_text=None)  # fmt: skip
    assert "seccion" in check(turn("Hablemos de tu trabajo.", section="rol"), opening=True,
                              story_text=None)  # fmt: skip
    assert check(turn("Ahora vamos a hacer un pequeño juego de rol. Soy mesero.", section="rol"),
                 opening=True, story_text=None) == []  # fmt: skip
    assert "seccion" in check(turn("Ahora vamos a hacer un juego de rol."), opening=False,
                              story_text=None)  # fmt: skip
    assert "fallo_tecnico" in check(turn(phrase("fallo_tecnico")), opening=False, story_text=None)
    closing = turn(phrase("cierre_examen", nombre="Alex"), section="opinion", finished=True,
                   source="codigo")  # fmt: skip
    assert check(closing, opening=False, story_text=None) == []


def test_retells_story() -> None:
    story = find_story("a2_mercado").texto
    copied = "Te cuento: " + " ".join(story.split()[:12])
    assert runner.retells_story(copied, story)
    assert not runner.retells_story("¿Qué te pareció la historia de Valentina?", story)
