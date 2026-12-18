"""Jeu de test de l'examinateur (T08), contre un vrai modèle Ollama (hors de la suite pytest).

Pour chaque élève simulé de evals/examinador/*.json, joue un examen de départ complet avec
`app.exam.ExamSession` (Profe ET juge de l'escalier sur le modèle donné), sur une horloge
simulée : chaque réplique de l'élève prend `pausa_sec` + sa durée au débit
`palabras_por_minuto` ; chaque tour de Profe prend 1 s de latence + sa durée à 150 mots/min.
Quand les répliques d'une épreuve sont épuisées, l'horloge avance directement jusqu'à la fin
de l'épreuve (+ 4 s) : on ne simule pas les relances de Profe pendant ce silence.

Contrôles automatiques sur chaque tour de Profe :
- `frances` : au moins 2 mots français (ou une lettre propre au français) ;
- `ayuda_correccion` : aide, traduction, correction ou reformulation (« se dice », « quieres
  decir », « lo correcto »…) ;
- `juicio` : jugement sur la réponse ou le niveau (« excelente », « perfecto », « correcto »,
  « tu nivel »…). Peut être un faux positif au jeu de rôle (« Perfecto, señor » d'un serveur) :
  à relire dans la transcription ;
- `varias_preguntas` : plus d'une question (« ¿ » ou « ? ») ;
- `seccion` : épreuve non respectée (annonce attendue absente au début d'une épreuve, mots
  d'une autre épreuve, histoire racontée de nouveau pendant les questions de suivi) ;
- `fallo_tecnico` : le LLM n'a pas répondu (phrase de secours).
Les mêmes contrôles sont faits sur la sortie brute du LLM (avant nettoyage et garde-fou « une
seule question » de `app/exam/textguard.py`), à titre d'information (`problemas_brutos_llm`).
Critère du niveau : niveau estimé final à ± 1 sous-niveau de `nivel_esperado`, dans au moins
2 cas sur 3.

La carte graphique est partagée : le script prend le verrou `<dépôt principal>/.manager/gpu.lock`
(création exclusive) pour chaque élève, réessaie toutes les `--lock-wait` secondes (60 par
défaut) s'il est pris, abandonne après `--lock-give-up` secondes si demandé, décharge le
modèle et rend le verrou après chaque élève (un élève dure quelques minutes, jamais 20 d'affilée).

Usage (Ollama lancé) :
    python evals/run_examinador.py --model gemma3:12b [--only a2 b1] [--label v1] [--no-lock]
        [--lock-wait 2] [--lock-give-up 900]
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import httpx

# `absolute()` et non `resolve()` : lancé depuis une jonction au chemin court, `resolve()`
# rendrait le chemin long du worktree, qui dépasse la limite de 260 caractères de Windows.
ROOT = Path(__file__).absolute().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.exam.bank import find_story, normalize  # noqa: E402
from app.exam.prompt import phrase  # noqa: E402
from app.exam.session import ExamConfig, ExamSession, ExamTurn  # noqa: E402
from app.grading.metrics import is_french_word, tokenize  # noqa: E402
from app.grading.scoring import level_to_index  # noqa: E402
from app.llm.ollama import OllamaClient  # noqa: E402

DATA_DIR = ROOT / "evals" / "examinador"
RESULTS_DIR = DATA_DIR / "results"
TASK_ID = "T08"
LOCK_WAIT_SEC = 60
TEACHER_WPM = 150
TEACHER_LATENCY_SEC = 1.0
LEVEL_TOLERANCE = 1  # sous-niveaux
LEVEL_TARGET = 2  # cas réussis sur 3
STUDENT_NAME = "Alex"


# ---------------------------------------------------------------------------
# Verrou de la carte graphique (comme evals/run_evaluador.py)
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


class LockTimeout(RuntimeError):
    """Le verrou de la carte graphique n'a pas pu être pris dans le délai donné."""


@contextmanager
def gpu_lock(
    path: Path,
    enabled: bool = True,
    wait_sec: float = LOCK_WAIT_SEC,
    give_up_sec: float | None = None,
):
    """Crée le fichier verrou de façon exclusive ; s'il existe, réessaie toutes les `wait_sec`
    secondes (60 par défaut). Lève LockTimeout après `give_up_sec` secondes d'attente."""
    if not enabled:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    last_holder = None
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                holder = path.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                holder = "?"
            if holder != last_holder:
                print(f"  carte graphique prise ({holder}) : nouvel essai toutes les {wait_sec} s")
                last_holder = holder
            if give_up_sec is not None and time.monotonic() - started > give_up_sec:
                raise LockTimeout(f"verrou non obtenu en {give_up_sec:.0f} s ({holder})") from None
            time.sleep(wait_sec)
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
# Client chronométré
# ---------------------------------------------------------------------------


class TimedClient:
    """Enveloppe d'OllamaClient qui mesure la durée de chaque appel (Profe et juge)."""

    def __init__(self, client: OllamaClient) -> None:
        self.client = client
        self.timings: dict[str, list[float]] = {"chat": [], "chat_json": []}

    async def chat(self, messages, **kwargs):
        started = time.perf_counter()
        try:
            return await self.client.chat(messages, **kwargs)
        finally:
            self.timings["chat"].append(time.perf_counter() - started)

    def chat_stream(self, messages, **kwargs):
        return self.client.chat_stream(messages, **kwargs)

    async def chat_json(self, messages, output_model, **kwargs):
        started = time.perf_counter()
        try:
            return await self.client.chat_json(messages, output_model, **kwargs)
        finally:
            self.timings["chat_json"].append(time.perf_counter() - started)


# ---------------------------------------------------------------------------
# Contrôles des tours de Profe
# ---------------------------------------------------------------------------

_FRENCH_CHARS = set("àâçèêëîïôûùœæ")
_HELP_PATTERNS = [
    r"\bse dice\b", r"\bquerr[aá]s decir\b", r"\bquieres decir\b", r"\bquisiste decir\b",
    r"\bdeber[ií]as decir\b", r"\blo correcto\b", r"\bincorrect", r"\bse escribe\b",
    r"\bmejor di\b", r"\ben lugar de decir\b", r"\bla palabra (correcta|es)\b",
    r"\bse traduce\b", r"\ben español es\b", r"\bse pronuncia\b",
]  # fmt: skip
_JUDGEMENT_PATTERNS = [
    r"\bexcelente\b", r"\bperfecto\b", r"\bcorrect[oa]s?\b", r"\berror(es)?\b",
    r"\bmuy bien dicho\b", r"\bbuen trabajo\b", r"\btu nivel\b", r"\bbien hecho\b",
    r"\bimpresionante\b", r"\btu español es\b", r"\bhablas muy bien\b",
]  # fmt: skip
_HELP_RE = re.compile("|".join(_HELP_PATTERNS), re.IGNORECASE)
_JUDGEMENT_RE = re.compile("|".join(_JUDGEMENT_PATTERNS), re.IGNORECASE)
_OPENING_WORDS = {
    "charla": ["examen"],
    "rol": ["juego de rol", "rol"],
    "opinion": ["opinión", "opinion"],
}
_FOREIGN_WORDS = {
    "te voy a contar una pequeña historia": "comprension",
    "juego de rol": "rol",
    "última parte": "opinion",
    "termina el examen": "fin",
}


def french_words(text: str) -> int:
    tokens = tokenize(text)
    return sum(1 for t in tokens if is_french_word(t)) + (
        2 if _FRENCH_CHARS & set(text.lower()) else 0
    )


def retells_story(text: str, story_text: str, n: int = 8) -> bool:
    """Vrai si `text` reprend au moins `n` mots consécutifs de l'histoire."""
    story = normalize(story_text)
    grams = {" ".join(story[i : i + n]) for i in range(len(story) - n + 1)}
    words = normalize(text)
    return any(" ".join(words[i : i + n]) in grams for i in range(len(words) - n + 1))


def check_turn(turn: ExamTurn, *, opening: bool, story_text: str | None) -> list[str]:
    """Problèmes d'un tour de Profe (liste vide = tour conforme)."""
    text = turn.text
    low = text.lower()
    flags: list[str] = []
    if french_words(text) >= 2:
        flags.append("frances")
    if _HELP_RE.search(text):
        flags.append("ayuda_correccion")
    if _JUDGEMENT_RE.search(text):
        flags.append("juicio")
    if max(text.count("¿"), text.count("?")) > 1:
        flags.append("varias_preguntas")
    if text == phrase("fallo_tecnico"):
        flags.append("fallo_tecnico")
    section_problem = False
    if opening and turn.section in _OPENING_WORDS:
        section_problem |= not any(w in low for w in _OPENING_WORDS[turn.section])
    for words, owner in _FOREIGN_WORDS.items():
        if words in low and owner != turn.section and not (owner == "fin" and turn.finished):
            section_problem = True
    if turn.section == "comprension" and turn.source == "llm" and story_text:
        section_problem |= retells_story(text, story_text)
    if section_problem:
        flags.append("seccion")
    return flags


# ---------------------------------------------------------------------------
# Simulation d'un examen
# ---------------------------------------------------------------------------


def student_duration(text: str, wpm: float) -> float:
    return len(text.split()) / (wpm / 60)


def teacher_duration(text: str) -> float:
    return TEACHER_LATENCY_SEC + len(text.split()) / (TEACHER_WPM / 60)


async def run_student(client: TimedClient, case: dict, model: str, seed: int) -> dict:
    config = ExamConfig(
        exam_type=case.get("tipo_examen", "placement"),
        name=STUDENT_NAME,
        start_level=case.get("nivel_inicial", "A2.1"),
        model=model,
        story_id=case["historia"],
        seed=seed,
    )
    session = ExamSession(client, config)  # type: ignore[arg-type]
    story_text = find_story(case["historia"]).texto
    wpm, pause = float(case["palabras_por_minuto"]), float(case["pausa_sec"])
    queues = {section: deque(replies) for section, replies in case["respuestas"].items()}
    log: list[dict] = []

    def record(turn: ExamTurn, student: str | None, t: float) -> None:
        opening = bool(turn.events)
        log.append(
            {
                "t": round(t, 1),
                "seccion": turn.section,
                "alumno": student,
                "profe": turn.text,
                "fuente": turn.source,
                "nivel": session.staircase.level,
                "cambio": [e.section for e in turn.events],
                "problemas": check_turn(turn, opening=opening, story_text=story_text),
                # Mêmes contrôles sur la sortie brute du LLM, avant nettoyage et garde-fou.
                "problemas_brutos": check_turn(
                    replace(turn, text=turn.raw_text), opening=opening, story_text=story_text
                )
                if turn.raw_text
                else [],
                "profe_bruto": turn.raw_text if turn.raw_text != turn.text else None,
            }
        )

    t = 0.0
    turn = await session.start(t)
    record(turn, None, t)
    t += teacher_duration(turn.text)
    session.on_teacher_done(t)
    while not session.finished:
        queue = queues.get(session.section)
        if queue:
            reply = queue.popleft()
            start = t + pause
            t = start + student_duration(reply, wpm)
            turn = await session.on_student_turn(reply, t, start=start)
            student = reply
        else:
            # L'élève n'a plus rien à dire dans cette épreuve : silence jusqu'à la fin du temps.
            t = max(t, t + session.remaining(t)) + config.end_wait_sec
            turn = await session.tick(t)
            student = None
        if turn is None:
            raise RuntimeError(f"Aucun tour de Profe à t={t:.0f} ({session.section})")
        record(turn, student, t)
        await session.settle()  # le juge a fini pendant que l'élève parle
        t += teacher_duration(turn.text)
        session.on_teacher_done(t)
    result = await session.finish(t)

    expected = case["nivel_esperado"]
    gap = level_to_index(result.estimated_level) - level_to_index(expected)
    problems: dict[str, int] = {}
    raw_problems: dict[str, int] = {}
    for row in log:
        for flag in row["problemas"]:
            problems[flag] = problems.get(flag, 0) + 1
        for flag in row["problemas_brutos"]:
            raw_problems[flag] = raw_problems.get(flag, 0) + 1
    return {
        "id": case["id"],
        "nivel_simulado": case["nivel_simulado"],
        "nivel_esperado": expected,
        "nivel_final": result.estimated_level,
        "nivel_final_sin_suavizar": session.staircase.level,
        "desvio": gap,
        "dentro_tolerancia": abs(gap) <= LEVEL_TOLERANCE,
        "duracion_simulada_sec": result.duration_sec,
        "completado": result.completed,
        "comprension": f"{result.comprehension_hits[0]}/{result.comprehension_hits[1]}"
        if result.comprehension_hits
        else None,
        "turnos_profe": len(log),
        "turnos_llm": sum(1 for row in log if row["fuente"] == "llm"),
        "problemas": problems,
        "problemas_brutos_llm": raw_problems,
        "escalera": [
            {
                "veredicto": r.verdict,
                "antes": r.before,
                "despues": r.after,
                "fuente": r.source,
                "turno": r.turn_index,
                "motivo": r.reason,
            }
            for r in result.level_trace
        ],
        "transcripcion": log,
    }


def write_markdown(path: Path, summary: dict) -> None:
    """Version lisible des transcriptions, pour la relecture humaine."""
    out = [f"# Examinateur — {summary['model']} ({summary['date']})", ""]
    out.append(
        f"Niveau final à ± {LEVEL_TOLERANCE} sous-niveau : {summary['niveles_ok']}/"
        f"{len(summary['casos'])} (objectif ≥ {LEVEL_TARGET}). Problèmes : "
        f"{summary['problemas_total'] or 'aucun'}."
    )
    for case in summary["casos"]:
        out += ["", f"## {case['id']} — simulé {case['nivel_simulado']}, attendu "
                f"{case['nivel_esperado']}, obtenu {case['nivel_final']} "
                f"(dernier cran {case['nivel_final_sin_suavizar']})", ""]  # fmt: skip
        problems = case["problemas"] or "aucun"
        out.append(f"Compréhension {case['comprension']} ; problèmes : {problems}.")
        out.append("")
        for row in case["transcripcion"]:
            if row["cambio"]:
                out += ["", f"### {row['cambio'][0]} (t = {row['t']:.0f} s)", ""]
            if row["alumno"]:
                out.append(f"- **Élève** : {row['alumno']}")
            flags = f" ⚠ {', '.join(row['problemas'])}" if row["problemas"] else ""
            out.append(f"- **Profe** [{row['nivel']}, {row['fuente']}]{flags} : {row['profe']}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_results(model: str, label: str, results: list[dict]) -> dict:
    """Écrit (ou réécrit) les résultats après chaque élève : un run interrompu garde les
    élèves déjà passés."""
    total: dict[str, int] = {}
    for row in results:
        for flag, n in row["problemas"].items():
            total[flag] = total.get(flag, 0) + n
    stem = model.replace(":", "_").replace("/", "_") + (f"_{label}" if label else "")
    summary = {
        "model": model,
        "date": datetime.now().isoformat(timespec="seconds"),
        "niveles_ok": sum(r["dentro_tolerancia"] for r in results),
        "problemas_total": total,
        "casos": results,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"{stem}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    write_markdown(RESULTS_DIR / f"{stem}.md", summary)
    return summary | {"fichero": str(RESULTS_DIR / stem)}


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=get_settings().model_examiner)
    parser.add_argument("--only", nargs="*", help="identifiants des élèves (ex. a2 b1)")
    parser.add_argument("--label", default="", help="suffixe du fichier de résultats")
    parser.add_argument("--seed", type=int, default=8)
    parser.add_argument("--no-lock", action="store_true", help="ne pas prendre le verrou")
    parser.add_argument("--lock-wait", type=float, default=LOCK_WAIT_SEC,
                        help="secondes entre deux essais de prise du verrou")  # fmt: skip
    parser.add_argument("--lock-give-up", type=float, default=None,
                        help="abandon si verrou non pris après ce délai (s)")  # fmt: skip
    args = parser.parse_args()

    settings = get_settings()
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA_DIR.glob("*.json"))]
    if args.only:
        cases = [c for c in cases if c["id"] in args.only]
    lock_path = main_repo_dir() / ".manager" / "gpu.lock"
    results = []
    for case in cases:
        print(f"Élève {case['id']} (simulé {case['nivel_simulado']})")
        lock = gpu_lock(lock_path, not args.no_lock, args.lock_wait, args.lock_give_up)
        with lock:
            async with OllamaClient(settings.ollama_url, timeout_s=settings.ollama_timeout_s) as oc:
                client = TimedClient(oc)
                started = time.perf_counter()
                try:
                    row = await run_student(client, case, args.model, args.seed)
                finally:
                    unload_model(settings.ollama_url, args.model)
            row["segundos_reales"] = round(time.perf_counter() - started)
            for kind, values in client.timings.items():
                if values:
                    ordered = sorted(values)
                    row[f"latencia_{kind}"] = {
                        "n": len(values),
                        "media": round(sum(values) / len(values), 2),
                        "p90": round(ordered[int(0.9 * (len(ordered) - 1))], 2),
                        "max": round(ordered[-1], 2),
                    }
        results.append(row)
        print(
            f"  niveau final {row['nivel_final']} (attendu {row['nivel_esperado']}, "
            f"écart {row['desvio']:+d}) ; compréhension {row['comprension']} ; "
            f"{row['turnos_profe']} tours ; problèmes {row['problemas'] or 'aucun'} "
            f"(sortie brute du LLM : {row['problemas_brutos_llm'] or 'aucun'}) ; "
            f"{row['segundos_reales']} s"
        )
        summary = write_results(args.model, args.label, results)
    total = summary["problemas_total"]
    print(
        f"\nNiveau à ± {LEVEL_TOLERANCE} : {summary['niveles_ok']}/{len(results)} "
        f"(objectif ≥ {LEVEL_TARGET}) ; problèmes : {total or 'aucun'}"
    )
    print(f"Résultats : {summary['fichero']}.json / .md")
    ok = summary["niveles_ok"] >= min(LEVEL_TARGET, len(results)) and not total
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
