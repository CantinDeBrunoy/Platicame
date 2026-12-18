"""Tests du jeu de test du correcteur et du comptage de evals/run_corrector.py (sans LLM)."""

import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from app.shared.types import ErrorCategory, ErrorItem

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def runner():
    spec = importlib.util.spec_from_file_location("run_corrector", ROOT / "evals/run_corrector.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dataset_meets_brief(runner) -> None:
    cases = runner.load_dataset(runner.DATASET)  # valide aussi catégories et fragments
    assert len(cases) >= 100
    assert sum(1 for c in cases if not c.expected) >= 25
    spain = [c for c in cases if any(e["category"] == "variante_espana" for e in c.expected)]
    assert len(spain) >= 10
    categories = Counter(e["category"] for c in cases for e in c.expected)
    assert set(categories) == {c.value for c in ErrorCategory}
    levels = {c.nivel[:2] for c in cases}
    assert {"A2", "B1", "B2", "C1"} <= levels


def item(original: str, category: str = "ser_estar") -> ErrorItem:
    return ErrorItem(id="x", original=original, correction="c", explanation_fr="e",
                     category=category, severity=2, turn_index=0)


def test_score_case(runner) -> None:
    from app.corrector.service import CorrectionResult

    case = runner.Case(
        phrase="Ayer yo soy muy cansado y quiere que vuelvo.",
        contexte="",
        nivel="B1.1",
        expected=[
            {"original": "soy muy cansado", "correction": "estaba", "category": "ser_estar"},
            {"original": "que vuelvo", "correction": "que vuelva", "category": "subjuntivo"},
        ],
    )
    result = CorrectionResult(
        errors=[item("yo soy"), item("Ayer", "otro")], doubtful=[item("que vuelvo", "subjuntivo")]
    )
    report = runner.Report(model="m", languagetool=True)
    detail = runner.score_case(case, result, report)

    assert [p["correct"] for p in detail["predicted"]] == [True, False]
    assert report.total.tp == 1 and report.total.predicted == 2
    assert report.total.found == 1 and report.total.expected == 2
    assert report.total.doubtful == 1
    assert report.category_right == 1
    assert [m["category"] for m in detail["missed"]] == ["subjuntivo"]
    assert report.clean_sentences == 0


def test_false_alarm_on_clean_sentence(runner) -> None:
    from app.corrector.service import CorrectionResult

    case = runner.Case(phrase="Hoy comí temprano.", contexte="", nivel="A2.1", expected=[])
    report = runner.Report(model="m", languagetool=True)
    runner.score_case(case, CorrectionResult(errors=[item("comí", "otro")]), report)
    runner.score_case(case, CorrectionResult(), report)
    assert report.clean_sentences == 2 and report.false_alarms == 1
    assert "50.0%" in runner.summary(report)


def test_spain_form_presented_as_error_is_a_false_correction(runner) -> None:
    from app.corrector.service import CorrectionResult

    case = runner.Case(
        phrase="Ayer cogí el autobús.", contexte="", nivel="A2.2",
        expected=[{"original": "cogí", "correction": "tomé", "category": "variante_espana"}],
    )
    report = runner.Report(model="m", languagetool=True)
    runner.score_case(case, CorrectionResult(errors=[item("cogí", "galicismo")]), report)
    runner.score_case(case, CorrectionResult(errors=[item("cogí", "variante_espana")]), report)
    assert report.total.tp == 1 and report.total.predicted == 2
    assert report.total.found == 1 and report.total.expected == 2


def test_spain_only_false_alarm_rate(runner) -> None:
    from app.corrector.service import CorrectionResult

    case = runner.Case(
        phrase="Mi coche es rojo.", contexte="", nivel="A2.2",
        expected=[{"original": "coche", "correction": "carro", "category": "variante_espana"}],
    )
    report = runner.Report(model="m", languagetool=True)
    runner.score_case(case, CorrectionResult(errors=[item("coche", "variante_espana")]), report)
    runner.score_case(case, CorrectionResult(errors=[item("es rojo", "ser_estar")]), report)
    runner.score_case(case, CorrectionResult(), report)
    assert report.spain_only_sentences == 3 and report.spain_only_false_alarms == 1
    assert "« forme d'Espagne seule » : 33.3%" in runner.summary(report)


def test_gpu_lock_is_exclusive(runner, tmp_path, monkeypatch) -> None:
    path = tmp_path / ".manager" / "gpu.lock"
    lock = runner.GpuLock(path)
    lock.acquire()
    assert path.read_text(encoding="utf-8").startswith("T03 ")
    other = runner.GpuLock(path)
    monkeypatch.setattr(runner.time, "sleep", lambda s: (_ for _ in ()).throw(TimeoutError))
    with pytest.raises(TimeoutError):  # pris : l'autre attend
        other.acquire()
    lock.release()
    assert not path.exists()


def test_gpu_lock_being_released_is_waited_for(runner, tmp_path, monkeypatch) -> None:
    """Verrou en cours de suppression par son détenteur (Windows : PermissionError)."""
    path = tmp_path / "gpu.lock"
    real_open = runner.os.open
    attempts = []

    def flaky_open(file, flags, *args):
        attempts.append(file)
        if len(attempts) == 1:
            raise PermissionError(13, "delete pending")
        return real_open(file, flags, *args)

    slept = []
    monkeypatch.setattr(runner.os, "open", flaky_open)
    monkeypatch.setattr(runner.time, "sleep", slept.append)
    lock = runner.GpuLock(path)
    lock.acquire()  # le fichier n'existe pas : la lecture échoue aussi, sans planter
    assert slept == [runner.LOCK_WAIT_S] and len(attempts) == 2
    assert path.exists()
    lock.release()


def test_summary_warns_scores_are_optimistic(runner) -> None:
    text = runner.summary(runner.Report(model="m", languagetool=True))
    assert "Scores optimistes" in text
