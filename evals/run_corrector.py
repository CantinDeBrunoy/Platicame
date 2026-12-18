"""Jeu de test du correcteur : précision, rappel, fausses alertes et latence, par catégorie.

Usage (Ollama et LanguageTool lancés) :
    python evals/run_corrector.py                       # modèle de Settings.model_corrector
    python evals/run_corrector.py --model gemma3:12b --model qwen3:14b
    python evals/run_corrector.py --no-languagetool     # mode dégradé

Règles de comptage :
- une erreur affichée en direct (`CorrectionResult.errors`) est un vrai positif si son
  `original` chevauche, dans la phrase, celui d'une erreur attendue, et si toutes deux sont
  des notes `variante_espana` ou toutes deux de vraies fautes ; sinon c'est une fausse
  correction (présenter « coche » comme une faute en apprend une à l'élève). Au-delà, la
  catégorie n'entre pas dans ce critère : elle est mesurée à part (« catégorie juste ») ;
- une erreur attendue est trouvée si au moins une erreur affichée la chevauche ;
- les corrections « douteuses » (non affichées en direct) sont comptées à part ;
- fausse alerte : phrase sans erreur attendue sur laquelle au moins une carte s'affiche ;
- fausse alerte « forme d'Espagne seule » : phrase dont toutes les erreurs attendues sont des
  `variante_espana`, sur laquelle au moins une carte de vraie faute s'affiche.

Attention : le prompt v4 et le lexique des formes d'Espagne ont été réglés sur ce jeu de test ;
ses scores sont donc optimistes (voir OPTIMISTIC_CAVEAT, repris dans chaque résumé).

La carte graphique étant partagée, le script prend le verrou `<dépôt principal>/.manager/gpu.lock`
(attente de 60 s s'il est pris), le rend au bout de 19 minutes d'affilée, puis le reprend.
"""

import argparse
import asyncio
import json
import os
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.corrector.filters import find_fragment  # noqa: E402
from app.corrector.languagetool import LanguageToolClient  # noqa: E402
from app.corrector.service import CorrectionResult, CorrectorService  # noqa: E402
from app.llm.ollama import OllamaClient  # noqa: E402
from app.shared.types import ErrorCategory  # noqa: E402

DATASET = ROOT / "evals" / "corrector" / "dataset.jsonl"
RESULTS_DIR = ROOT / "evals" / "corrector" / "results"
TASK_ID = "T03"
OPTIMISTIC_CAVEAT = (
    "> **Scores optimistes.** Le prompt `prompts/05_corrector.md` (v4) et le lexique du "
    "garde-fou des formes d'Espagne (`app/corrector/spain.py`) ont été réglés sur ce même jeu "
    "de test : ces chiffres surestiment la qualité sur des phrases nouvelles. Une partie mise "
    "de côté, jamais vue pendant les réglages, reste à créer."
)
LOCK_WAIT_S = 60
LOCK_MAX_HOLD_S = 19 * 60


# ---------------------------------------------------------------------------
# Verrou de la carte graphique
# ---------------------------------------------------------------------------


def default_lock_path() -> Path:
    """`<dépôt principal>/.manager/gpu.lock`, le dépôt principal étant celui des worktrees."""
    env = os.environ.get("PLATICAME_GPU_LOCK")
    if env:
        return Path(env)
    try:
        common = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        return Path(common).parent / ".manager" / "gpu.lock"
    except (OSError, subprocess.CalledProcessError):
        return ROOT / ".manager" / "gpu.lock"


class GpuLock:
    """Verrou exclusif sur un fichier (création atomique). Désactivé si `path` vaut None."""

    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.acquired_at: float | None = None

    def acquire(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):
                # Sous Windows, un verrou en cours de suppression par son détenteur lève
                # PermissionError, à l'ouverture comme à la lecture : on le traite comme pris.
                try:
                    holder = self.path.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    holder = "en cours de libération"
                print(f"  carte graphique prise ({holder}) : nouvel essai dans {LOCK_WAIT_S} s")
                time.sleep(LOCK_WAIT_S)
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"{TASK_ID} {datetime.now().isoformat(timespec='seconds')}\n")
            self.acquired_at = time.monotonic()
            return

    def release(self) -> None:
        if self.path is None or self.acquired_at is None:
            return
        self.path.unlink(missing_ok=True)
        self.acquired_at = None

    def breathe(self) -> None:
        """Rend le verrou s'il est tenu depuis trop longtemps, laisse passer les autres, reprend."""
        if self.acquired_at is not None and time.monotonic() - self.acquired_at > LOCK_MAX_HOLD_S:
            print(f"  verrou tenu depuis 19 min : pause de {LOCK_WAIT_S} s")
            self.release()
            time.sleep(LOCK_WAIT_S)
            self.acquire()

    def __enter__(self) -> "GpuLock":
        self.acquire()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.release()


# ---------------------------------------------------------------------------
# Jeu de test et comptage
# ---------------------------------------------------------------------------


@dataclass
class Case:
    phrase: str
    contexte: str
    nivel: str
    expected: list[dict]


def load_dataset(path: Path) -> list[Case]:
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        for error in row["erreurs_attendues"]:
            ErrorCategory(error["category"])  # catégorie valide
            if find_fragment(error["original"], row["phrase"]) is None:
                raise ValueError(f"ligne {number} : « {error['original']} » absent de la phrase")
        cases.append(Case(row["phrase"], row.get("contexte", ""), row["nivel"],
                          row["erreurs_attendues"]))
    return cases


def overlaps(a: tuple[int, int] | None, b: tuple[int, int] | None) -> bool:
    return a is not None and b is not None and a[0] < b[1] and b[0] < a[1]


@dataclass
class Counts:
    tp: int = 0  # erreurs affichées justes (précision)
    predicted: int = 0
    found: int = 0  # erreurs attendues trouvées (rappel)
    expected: int = 0
    doubtful: int = 0

    @property
    def precision(self) -> float | None:
        return self.tp / self.predicted if self.predicted else None

    @property
    def recall(self) -> float | None:
        return self.found / self.expected if self.expected else None


@dataclass
class Report:
    model: str
    languagetool: bool
    by_category: dict[str, Counts] = field(default_factory=lambda: defaultdict(Counts))
    total: Counts = field(default_factory=Counts)
    category_right: int = 0
    category_pairs: int = 0
    clean_sentences: int = 0
    false_alarms: int = 0
    spain_only_sentences: int = 0  # phrases dont les seules « erreurs » sont des formes d'Espagne
    spain_only_false_alarms: int = 0  # ... sur lesquelles une vraie faute est affichée
    llm_failures: int = 0
    latencies: list[float] = field(default_factory=list)
    lt_latencies: list[float] = field(default_factory=list)
    details: list[dict] = field(default_factory=list)


def score_case(case: Case, result: CorrectionResult, report: Report) -> dict:
    expected_spans = [find_fragment(e["original"], case.phrase) for e in case.expected]
    found = [False] * len(case.expected)
    predictions = []
    for item in result.errors:
        span = find_fragment(item.original, case.phrase)
        category = item.category.value
        is_note = category == ErrorCategory.VARIANTE_ESPANA
        # Une forme d'Espagne présentée comme une faute (ou l'inverse) est une fausse correction.
        hits = [
            i for i, s in enumerate(expected_spans)
            if overlaps(span, s)
            and (case.expected[i]["category"] == ErrorCategory.VARIANTE_ESPANA) == is_note
        ]
        correct = bool(hits)
        for i in hits:
            found[i] = True
        report.total.predicted += 1
        report.by_category[category].predicted += 1
        if correct:
            report.total.tp += 1
            report.by_category[category].tp += 1
            report.category_pairs += 1
            if any(case.expected[i]["category"] == category for i in hits):
                report.category_right += 1
        predictions.append({"original": item.original, "correction": item.correction,
                            "category": category, "severity": item.severity,
                            "explanation": item.explanation_fr, "correct": correct})
    for expected, was_found in zip(case.expected, found, strict=True):
        report.total.expected += 1
        report.by_category[expected["category"]].expected += 1
        if was_found:
            report.total.found += 1
            report.by_category[expected["category"]].found += 1
    for item in result.doubtful:
        report.total.doubtful += 1
        report.by_category[item.category.value].doubtful += 1
    if not case.expected:
        report.clean_sentences += 1
        if result.errors:
            report.false_alarms += 1
    elif all(e["category"] == ErrorCategory.VARIANTE_ESPANA for e in case.expected):
        report.spain_only_sentences += 1
        if any(item.category != ErrorCategory.VARIANTE_ESPANA for item in result.errors):
            report.spain_only_false_alarms += 1
    if result.llm_failed:
        report.llm_failures += 1
    return {
        "phrase": case.phrase,
        "nivel": case.nivel,
        "expected": case.expected,
        "missed": [e for e, f in zip(case.expected, found, strict=True) if not f],
        "predicted": predictions,
        "doubtful": [{"original": d.original, "correction": d.correction,
                      "category": d.category.value} for d in result.doubtful],
        "rejected": [{"original": r.error.original, "correction": r.error.correction,
                      "reason": r.reason.value} for r in result.rejected],
        "good_points": result.good_points,
        "latency_s": round(result.latency_s, 3),
        "llm_failed": result.llm_failed,
    }


# ---------------------------------------------------------------------------
# Résumé
# ---------------------------------------------------------------------------


def fmt(value: float | None) -> str:
    return "  -  " if value is None else f"{value:5.2f}"


def summary(report: Report) -> str:
    t = report.total
    fa_rate = report.false_alarms / report.clean_sentences if report.clean_sentences else 0.0
    spain_rate = (
        report.spain_only_false_alarms / report.spain_only_sentences
        if report.spain_only_sentences
        else 0.0
    )
    lat = report.latencies
    lines = [
        f"## Correcteur — {report.model} "
        f"({'avec' if report.languagetool else 'sans'} LanguageTool)",
        "",
        OPTIMISTIC_CAVEAT,
        "",
        f"- Phrases : {len(report.details)} ({report.clean_sentences} sans erreur) ; "
        f"échecs du LLM : {report.llm_failures}",
        f"- **Précision : {fmt(t.precision).strip()}** ({t.tp}/{t.predicted} cartes justes)",
        f"- **Rappel : {fmt(t.recall).strip()}** ({t.found}/{t.expected} erreurs trouvées)",
        f"- **Fausses alertes sur les phrases correctes : {fa_rate:.1%}** "
        f"({report.false_alarms}/{report.clean_sentences})",
        f"- **Fausses alertes sur les phrases « forme d'Espagne seule » : {spain_rate:.1%}** "
        f"({report.spain_only_false_alarms}/{report.spain_only_sentences} avec une vraie faute "
        f"affichée)",
        f"- Catégorie juste parmi les cartes justes : "
        f"{report.category_right}/{report.category_pairs}",
        f"- Corrections douteuses (écartées par la revérification LanguageTool) : {t.doubtful}",
    ]
    if lat:
        lines.append(
            f"- **Latence moyenne : {statistics.mean(lat):.2f} s** par phrase "
            f"(médiane {statistics.median(lat):.2f} s, max {max(lat):.2f} s ; "
            f"dont LanguageTool {statistics.mean(report.lt_latencies) * 1000:.0f} ms en moyenne)"
        )
    lines += [
        "",
        "| Catégorie | Précision | Cartes | Rappel | Attendues | Douteuses |",
        "|---|---|---|---|---|---|",
    ]
    for category in ErrorCategory:
        c = report.by_category.get(category.value, Counts())
        lines.append(
            f"| {category.value} | {fmt(c.precision)} | {c.tp}/{c.predicted} | "
            f"{fmt(c.recall)} | {c.found}/{c.expected} | {c.doubtful} |"
        )
    lines.append(f"| **total** | {fmt(t.precision)} | {t.tp}/{t.predicted} | "
                 f"{fmt(t.recall)} | {t.found}/{t.expected} | {t.doubtful} |")

    wrong = [(d["phrase"], p) for d in report.details for p in d["predicted"] if not p["correct"]]
    if wrong:
        lines += ["", "### Fausses corrections", ""]
        lines += [f"- « {phrase} » : « {p['original']} » → « {p['correction']} » "
                  f"({p['category']})" for phrase, p in wrong]
    missed = [(d["phrase"], m) for d in report.details for m in d["missed"]]
    if missed:
        lines += ["", "### Erreurs manquées", ""]
        lines += [f"- « {phrase} » : « {m['original']} » ({m['category']})"
                  for phrase, m in missed]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Lancement
# ---------------------------------------------------------------------------


async def run_model(model: str, cases: list[Case], use_lt: bool, lock: GpuLock) -> Report:
    settings = get_settings()
    report = Report(model=model, languagetool=use_lt)
    lt = LanguageToolClient(settings.languagetool_url) if use_lt else None
    async with OllamaClient(settings.ollama_url, timeout_s=settings.ollama_timeout_s,
                            keep_alive="10m") as llm:
        service = CorrectorService(llm, lt, model=model, settings=settings)
        # Chauffe : charge le modèle en mémoire, hors mesure.
        await service.analyze("Hola, me llamo Pierre.", level="A2.1", turn_index=0)
        for index, case in enumerate(cases, 1):
            lock.breathe()
            result = await service.analyze(case.phrase, level=case.nivel, turn_index=0,
                                           context=case.contexte)
            report.latencies.append(result.latency_s)
            report.lt_latencies.append(result.languagetool_latency_s)
            detail = score_case(case, result, report)
            report.details.append(detail)
            marks = "".join("✓" if p["correct"] else "✗" for p in detail["predicted"]) or "·"
            print(f"  [{index:3}/{len(cases)}] {result.latency_s:5.2f} s {marks:6} "
                  f"{case.phrase[:70]}")
    if lt is not None:
        await lt.aclose()
    return report


def unload(model: str) -> None:
    """Décharge le modèle d'Ollama (keep_alive = 0) pour rendre la mémoire vidéo."""
    import httpx

    try:
        httpx.post(f"{get_settings().ollama_url}/api/generate",
                   json={"model": model, "keep_alive": 0}, timeout=30)
    except httpx.HTTPError:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", action="append",
                        help="modèle Ollama (répétable) ; par défaut Settings.model_corrector")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--limit", type=int, default=None, help="n'évaluer que les N premières")
    parser.add_argument("--no-languagetool", action="store_true", help="mode dégradé")
    parser.add_argument("--lock-file", type=Path, default=None,
                        help="verrou de la carte graphique (défaut : dépôt principal)")
    parser.add_argument("--no-lock", action="store_true", help="ne pas prendre le verrou")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    models = args.model or [get_settings().model_corrector]
    cases = load_dataset(args.dataset)[: args.limit]
    lock = GpuLock(None if args.no_lock else (args.lock_file or default_lock_path()))
    args.out_dir.mkdir(parents=True, exist_ok=True)

    summaries = []
    for model in models:
        print(f"\n=== {model} : {len(cases)} phrases ===")
        with lock:
            try:
                report = asyncio.run(run_model(model, cases, not args.no_languagetool, lock))
            finally:
                unload(model)
        text = summary(report)
        summaries.append(text)
        stem = model.replace(":", "_").replace("/", "_")
        suffix = "" if report.languagetool else "_sans_lt"
        (args.out_dir / f"{stem}{suffix}.md").write_text(text, encoding="utf-8")
        (args.out_dir / f"{stem}{suffix}.json").write_text(
            json.dumps(report.details, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    print()
    print("\n".join(summaries))


if __name__ == "__main__":
    main()
