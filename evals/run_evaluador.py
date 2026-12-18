"""Jeu de test de l'évaluateur, contre un vrai modèle Ollama (hors de la suite pytest).

Pour chaque transcription de evals/evaluador/*.json :
- calcule les indicateurs en code (app.grading.metrics), complétés par la clé `metricas`
  du fichier (ex. `aciertos_comprension` d'un examen) ;
- appelle l'évaluateur `--runs` fois (3 par défaut) sur la même transcription ;
- compare chaque note finale (après les règles du code : demi-points, données insuffisantes)
  à `notas_referencia` ± `tolerancia`.

Rapporte : la part des notes dans la tolérance (critère : ≥ 80 %), et la stabilité = écart
maximal entre passages pour une même transcription et une même compétence (critère : ≤ 2).

La carte graphique est partagée : le script prend le verrou `<dépôt principal>/.manager/gpu.lock`
(création exclusive) pour chaque transcription, attend 60 s s'il est pris, décharge le modèle
et rend le verrou après chaque transcription (jamais 20 minutes d'affilée).

Usage (Ollama lancé) :
    python evals/run_evaluador.py [--model qwen3:14b] [--runs 3] [--only b1 b2] [--no-lock]
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.grading.evaluator import EvaluationContext, EvaluatorError, evaluate_session  # noqa: E402
from app.grading.metrics import TimedLine, compute_metrics  # noqa: E402
from app.grading.reports import final_grades  # noqa: E402
from app.grading.scoring import SKILLS, global_level, weighted_average  # noqa: E402
from app.llm.ollama import OllamaClient  # noqa: E402
from app.shared.types import ErrorItem  # noqa: E402

DATA_DIR = ROOT / "evals" / "evaluador"
RESULTS_DIR = DATA_DIR / "resultados"
TASK_ID = "T04"
LOCK_WAIT_SEC = 60
ACCURACY_TARGET = 0.80
STABILITY_TARGET = 2.0


# ---------------------------------------------------------------------------
# Verrou de la carte graphique
# ---------------------------------------------------------------------------


def main_repo_dir() -> Path:
    """Dossier du dépôt principal (le worktree partage son .git avec lui)."""
    try:
        common = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return Path(common).parent
    except (OSError, subprocess.CalledProcessError):
        return ROOT


@contextmanager
def gpu_lock(path: Path, enabled: bool = True):
    """Crée le fichier verrou de façon exclusive ; attend 60 s et réessaie s'il existe."""
    if not enabled:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            holder = path.read_text(encoding="utf-8", errors="replace").strip()
            print(f"  carte graphique prise ({holder}) : nouvel essai dans {LOCK_WAIT_SEC} s")
            time.sleep(LOCK_WAIT_SEC)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f"{TASK_ID} {datetime.now().isoformat(timespec='seconds')}\n")
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def unload_model(base_url: str, model: str) -> None:
    """Libère la mémoire vidéo avant de rendre le verrou (keep_alive = 0)."""
    try:
        httpx.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={"model": model, "keep_alive": 0},
            timeout=60,
        )
    except httpx.HTTPError as exc:
        print(f"  (déchargement du modèle impossible : {exc})")


# ---------------------------------------------------------------------------
# Chargement d'un cas
# ---------------------------------------------------------------------------


def load_case(path: Path) -> tuple[dict, EvaluationContext]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    lines = [
        TimedLine(
            speaker=row["speaker"],
            text=row["text"],
            start=row.get("start"),
            end=row.get("end"),
            confidence=row.get("confianza"),
        )
        for row in doc["transcripcion"]
    ]
    sections = None
    if doc["tipo_sesion"] != "conversacion":
        sections = [row["seccion"] for row in doc["transcripcion"]]
    errors = [ErrorItem.model_validate(e) for e in doc.get("errores", [])]
    metrics = compute_metrics(lines, errors)
    if doc.get("metricas"):
        metrics = metrics.model_copy(update=doc["metricas"])
    ctx = EvaluationContext(
        session_type=doc["tipo_sesion"],
        target_level=doc["nivel_objetivo"],
        current_level=doc["nivel_actual"],
        transcript=lines,
        errors=errors,
        metrics=metrics,
        history=doc.get("historial") or [],
        mission=doc.get("mision"),
        sections=sections,
    )
    return doc, ctx


# ---------------------------------------------------------------------------
# Évaluation
# ---------------------------------------------------------------------------


async def run_case(
    client: OllamaClient, path: Path, model: str, runs: int, think: bool | None
) -> dict:
    doc, ctx = load_case(path)
    reference = doc["notas_referencia"]
    tolerance = float(doc.get("tolerancia", 2.0))
    passes = []
    for n in range(runs):
        started = time.perf_counter()
        try:
            output = await evaluate_session(client, ctx, model=model, think=think)
        except EvaluatorError as exc:
            print(f"  passage {n + 1} : ÉCHEC ({exc})")
            passes.append({"error": str(exc), "seconds": round(time.perf_counter() - started)})
            continue
        grades = final_grades(
            output,
            ctx.metrics,
            ctx.history,
            use_history=not ctx.is_exam,
            errors=ctx.errors,
            level=None if ctx.session_type == "examen_placement" else ctx.target_level,
        )
        seconds = round(time.perf_counter() - started, 1)
        row = {
            "grades": grades.grades,
            "llm_grades": grades.llm_grades,
            "caps": {
                skill: [c.cap_id for c in a.caps]
                for skill, a in grades.adjustments.items()
                if a.caps
            },
            "levels": grades.levels,
            "average": grades.average,
            "global_level": global_level(grades.levels),
            "seconds": seconds,
            "sections": {s.id: s.nota20 for s in output.secciones or []},
            "comment": output.comentario_fr,
            "justifications": {c.skill: c.justificacion for c in output.competencias},
        }
        passes.append(row)
        shown = " ".join(f"{s[:4]}={grades.grades[s]:>4}" for s in SKILLS)
        print(f"  passage {n + 1} ({seconds} s) : {shown} | moy {grades.average:.2f}")
    ok_passes = [p for p in passes if "grades" in p]
    within = total = 0
    spread: dict[str, float] = {}
    for skill in SKILLS:
        values = [p["grades"][skill] for p in ok_passes]
        total += len(values)
        within += sum(1 for v in values if abs(v - reference[skill]) <= tolerance)
        spread[skill] = max(values) - min(values) if values else 0.0
    return {
        "file": path.name,
        "set": doc.get("conjunto", "ajuste"),
        "reference": reference,
        "reference_average": weighted_average(reference),
        "tolerance": tolerance,
        "expected_level": doc.get("nivel_esperado"),
        "passes": passes,
        "failed_passes": len(passes) - len(ok_passes),
        "within": within,
        "total": total,
        "spread": spread,
        "max_spread": max(spread.values()) if spread else 0.0,
    }


def summarize_by_set(results: list[dict]) -> dict[str, dict]:
    """Chiffres séparés par jeu : « ajuste » (a servi à régler le prompt) et « control »
    (jamais vu pendant le réglage)."""
    out: dict[str, dict] = {}
    for name in sorted({r["set"] for r in results}):
        rows = [r for r in results if r["set"] == name]
        within = sum(r["within"] for r in rows)
        total = sum(r["total"] for r in rows)
        out[name] = {
            "within": within,
            "total": total,
            "accuracy": round(within / total, 3) if total else 0.0,
            "max_spread": max((r["max_spread"] for r in rows), default=0.0),
        }
    return out


async def main_async(args: argparse.Namespace) -> int:
    settings = get_settings()
    model = args.model or settings.model_evaluator
    files = sorted(DATA_DIR.glob("*.json"))
    if args.only:
        files = [f for f in files if f.stem in args.only]
    think = True if args.think else None  # None = défaut du modèle (false pour qwen3)
    lock_path = main_repo_dir() / ".manager" / "gpu.lock"
    print(f"Modèle : {model} — {len(files)} transcriptions × {args.runs} passages")
    print(f"Verrou : {lock_path if not args.no_lock else 'désactivé'}")

    results = []
    async with OllamaClient(settings.ollama_url, timeout_s=args.timeout) as client:
        for path in files:
            print(f"\n{path.name}")
            with gpu_lock(lock_path, enabled=not args.no_lock):
                try:
                    results.append(await run_case(client, path, model, args.runs, think))
                finally:
                    unload_model(settings.ollama_url, model)

    within = sum(r["within"] for r in results)
    total = sum(r["total"] for r in results)
    accuracy = within / total if total else 0.0
    max_spread = max((r["max_spread"] for r in results), default=0.0)
    failed = sum(r["failed_passes"] for r in results)

    print("\n=== Résumé ===")
    header = ("transcription", "dans la tol.", "écart max", "moy. réf", "moy. obt.")
    print(f"{header[0]:<24}{header[1]:>14}{header[2]:>11}{header[3]:>10}{header[4]:>11}")
    for r in results:
        averages = [p["average"] for p in r["passes"] if "average" in p]
        got = sum(averages) / len(averages) if averages else float("nan")
        print(
            f"{r['file']:<24}{r['within']:>8}/{r['total']:<5}{r['max_spread']:>11.1f}"
            f"{r['reference_average']:>10.2f}{got:>11.2f}"
        )
        if r["expected_level"]:
            levels = [p["global_level"] for p in r["passes"] if "global_level" in p]
            print(f"   niveau attendu {r['expected_level']}, obtenu : {', '.join(levels)}")
    print(f"\nNotes dans la tolérance : {within}/{total} = {accuracy:.0%} (objectif ≥ 80 %)")
    print(f"Stabilité (écart maximal entre passages) : {max_spread:.1f} (objectif ≤ 2)")
    by_set = summarize_by_set(results)
    for name, stats in by_set.items():
        print(
            f"  jeu « {name} » : {stats['within']}/{stats['total']} = {stats['accuracy']:.0%}, "
            f"écart max {stats['max_spread']:.1f}"
        )
    print(f"Passages en échec : {failed}")

    RESULTS_DIR.mkdir(exist_ok=True)
    # Nom court : le chemin du dépôt est long et Windows refuse au-delà de 260 caractères
    # (« qwen3_14b_inedito.json » a échoué). Le modèle est noté dans le fichier.
    stem = args.suffix or model.replace(":", "_").replace("/", "_")
    out = RESULTS_DIR / f"{stem}.json"
    summary = {
        "model": model,
        "think": args.think,
        "date": datetime.now().isoformat(timespec="seconds"),
        "runs": args.runs,
        "accuracy": round(accuracy, 3),
        "within": within,
        "total": total,
        "max_spread": max_spread,
        "by_set": by_set,
        "failed_passes": failed,
        "cases": results,
    }
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Détails : {out.relative_to(ROOT)}")
    ok = accuracy >= ACCURACY_TARGET and max_spread <= STABILITY_TARGET and not failed
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", help="modèle Ollama (défaut : Settings.model_evaluator)")
    parser.add_argument("--runs", type=int, default=3, help="passages par transcription")
    parser.add_argument("--only", nargs="*", help="noms de fichiers sans .json")
    parser.add_argument("--timeout", type=float, default=600.0, help="délai par appel (s)")
    parser.add_argument("--think", action="store_true", help="laisser le modèle réfléchir")
    parser.add_argument("--no-lock", action="store_true", help="ne pas prendre le verrou")
    parser.add_argument(
        "--suffix", help="nom du fichier de résultats (« inedito » → resultados/inedito.json)"
    )
    sys.exit(asyncio.run(main_async(parser.parse_args())))


if __name__ == "__main__":
    main()
