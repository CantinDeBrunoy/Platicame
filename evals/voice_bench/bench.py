"""Banc d'écoute des voix de Profe : la même réplique dite par chaque voix candidate.

Pour chaque voix dont les fichiers sont présents (rien n'est téléchargé ici), le banc :
- charge le modèle (temps de chargement, mémoire de la carte avant / après) ;
- synthétise la première phrase seule, comme dans l'appel (Pipecat envoie les phrases une
  par une à la synthèse) : c'est ce temps qui s'ajoute à la latence ressentie ;
- synthétise la réplique complète (durée de l'audio, facteur temps réel) ;
- écrit `out/<voix>.wav` et une page d'écoute `out/index.html` (lecteurs côte à côte +
  mesures), à ouvrir dans un navigateur.

Les temps sont des médianes sur `--repeat` essais, après un essai de chauffe.
Les voix sur processeur ne prennent pas la carte : pas besoin du verrou GPU pour elles.

Usage : python evals/voice_bench/bench.py [--only kokoro] [--repeat 3]
"""

import argparse
import base64
import html
import json
import re
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent / "out"
MODELS = Path.home() / ".cache" / "platicame"

# Réplique type de Profe (B1, espagnol du Mexique) : réaction courte, reformulation, question
# ouverte à l'imparfait. Vocabulaire latino (« qué padre », « computadoras », « oye »).
LINE = (
    "¡Ah, qué padre! O sea que haces programas para las tiendas de Intermarché. "
    "Oye, y cuando eras niño, ¿ya te gustaban las computadoras?"
)


def sentences(text: str) -> list[str]:
    """Découpe comme l'agrégateur de Pipecat : fin de phrase sur . ! ? suivis d'un espace."""
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


@dataclass
class Candidate:
    """Une voix candidate et ce qu'on sait d'elle (fiche, licence)."""

    key: str
    label: str
    engine: str  # kokoro | piper
    files: list[Path]
    voice: str = ""
    lang: str = "es-419"
    device: str = "CPU"
    size: str = ""
    license: str = ""
    source: str = ""
    notes: str = ""

    @property
    def present(self) -> bool:
        return all(f.is_file() for f in self.files)


KOKORO = MODELS / "kokoro"
PIPER = MODELS / "piper"
KOKORO_SRC = "github.com/thewh1teagle/kokoro-onnx (releases model-files-v1.0)"
PIPER_SRC = "huggingface.co/rhasspy/piper-voices"

CANDIDATES = [
    *[
        Candidate(
            key=f"kokoro-fp32-{voice}",
            label=f"Kokoro v1.0 fp32 — {voice}",
            engine="kokoro",
            files=[KOKORO / "kokoro-v1.0.onnx", KOKORO / "voices-v1.0.bin"],
            voice=voice,
            size="326 Mo + 28 Mo (déjà présent)",
            license="Apache-2.0",
            source=KOKORO_SRC,
            notes=note,
        )
        for voice, note in [
            ("em_alex", "voix actuelle de Profe"),
            ("ef_dora", "voix féminine (utilisée pour l'élève dans les mesures)"),
            ("em_santa", "voix masculine"),
        ]
    ],
    *[
        Candidate(
            key=f"piper-{name}",
            label=f"Piper — {name}",
            engine="piper",
            files=[PIPER / f"{name}.onnx", PIPER / f"{name}.onnx.json"],
            lang="",
            size=size,
            license=license_,
            source=PIPER_SRC,
            notes=note,
        )
        for name, size, license_, note in [
            (
                "es_MX-claude-high",
                "63 Mo",
                "code GPL-3.0 ; données Apache-2.0",
                "Mexique, qualité « high », 22 kHz",
            ),
            (
                "es_MX-ald-medium",
                "63 Mo",
                "code GPL-3.0 ; données Unlicense",
                "Mexique, qualité « medium », 22 kHz",
            ),
        ]
    ],
]


@dataclass
class Result:
    key: str
    label: str
    device: str
    size: str
    license: str
    source: str
    notes: str
    load_s: float = 0.0
    first_sentence_ms: float = 0.0
    full_ms: float = 0.0
    audio_s: float = 0.0
    rtf: float = 0.0
    vram_before_mib: int | None = None
    vram_after_mib: int | None = None
    wav: str = ""
    error: str = ""
    runs_first_ms: list[float] = field(default_factory=list)


def gpu_used_mib() -> int | None:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout
        return int(out.strip().splitlines()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def load(candidate: Candidate):
    """Charge le modèle ; renvoie une fonction texte → (échantillons float32, fréquence)."""
    if candidate.engine == "kokoro":
        from app.voice.config import VoiceSettings
        from app.voice.services import load_kokoro

        model_file, voices_file = candidate.files
        settings = VoiceSettings(_env_file=None)
        if model_file.name != "kokoro-v1.0.onnx":
            # load_kokoro lit les fichiers standard : on charge la variante directement.
            import onnxruntime as ort
            from kokoro_onnx import Kokoro

            options = ort.SessionOptions()
            options.intra_op_num_threads = settings.kokoro_threads
            options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            session = ort.InferenceSession(
                str(model_file), sess_options=options, providers=["CPUExecutionProvider"]
            )
            kokoro = Kokoro.from_session(session, str(voices_file))
        else:
            kokoro = load_kokoro(settings)

        def speak(text: str):
            return kokoro.create(text, voice=candidate.voice, lang=candidate.lang, speed=0.95)

        return speak
    if candidate.engine == "piper":
        from piper_tts import PiperVoice

        voice = PiperVoice.load(candidate.files[0], config_path=candidate.files[1])

        def speak(text: str):
            chunks = list(voice.synthesize(text))
            audio = np.concatenate([c.audio_int16_array for c in chunks]).astype(np.float32)
            return audio / 32768.0, chunks[0].sample_rate

        return speak
    raise ValueError(f"Moteur inconnu : {candidate.engine}")


def long_path(path: Path) -> str:
    """Chemin utilisable même au-delà de la limite de 260 caractères de Windows."""
    target = str(path.resolve())
    if sys.platform == "win32" and len(target) >= 240:
        target = "\\\\?\\" + target
    return target


def wav_data_uri(path: Path) -> str:
    """WAV intégré à la page : le navigateur ne lit pas les fichiers au chemin trop long."""
    with open(long_path(path), "rb") as wav:
        return "data:audio/wav;base64," + base64.b64encode(wav.read()).decode("ascii")


def write_wav(path: Path, audio: np.ndarray, rate: int) -> None:
    """WAV 16 bits mono, écrit même si le chemin dépasse la limite de Windows."""
    import wave

    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(long_path(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)


def bench(candidate: Candidate, repeat: int) -> Result:
    info = {k: getattr(candidate, k) for k in ("key", "label", "device", "size", "license")}
    result = Result(**info, source=candidate.source, notes=candidate.notes)
    result.vram_before_mib = gpu_used_mib()
    start = time.perf_counter()
    speak = load(candidate)
    result.load_s = round(time.perf_counter() - start, 2)
    first = sentences(LINE)[0]
    speak(first)  # chauffe
    firsts, fulls = [], []
    for _ in range(repeat):
        t0 = time.perf_counter()
        speak(first)
        firsts.append((time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter()
        parts = [speak(s) for s in sentences(LINE)]
        fulls.append((time.perf_counter() - t0) * 1000)
    result.vram_after_mib = gpu_used_mib()
    rate = parts[0][1]
    pause = np.zeros(int(0.25 * rate), np.float32)  # pause entre phrases, comme à l'appel
    audio = np.concatenate([np.concatenate([np.asarray(a, np.float32), pause]) for a, _ in parts])
    result.runs_first_ms = [round(x) for x in firsts]
    result.first_sentence_ms = round(statistics.median(firsts))
    result.full_ms = round(statistics.median(fulls))
    result.audio_s = round(len(audio) / rate, 2)
    result.rtf = round(result.full_ms / 1000 / result.audio_s, 3)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{candidate.key}.wav"
    write_wav(path, audio, rate)
    result.wav = path.name
    return result


def write_page(results: list[Result], missing: list[Candidate]) -> Path:
    """Page d'écoute : un lecteur par voix et ses mesures."""
    rows = []
    for r in results:
        if r.error:
            rows.append(
                f"<tr><td>{html.escape(r.label)}</td><td colspan=7>Erreur : "
                f"{html.escape(r.error)}</td></tr>"
            )
            continue
        vram = ""
        if r.vram_before_mib is not None and r.vram_after_mib is not None:
            vram = f"{r.vram_after_mib - r.vram_before_mib:+d} Mio"
        rows.append(
            "<tr>"
            f"<td><b>{html.escape(r.label)}</b><br><small>{html.escape(r.notes)}</small></td>"
            f"<td><audio controls src='{wav_data_uri(OUT / r.wav)}'></audio></td>"
            f"<td class=n>{r.first_sentence_ms} ms</td>"
            f"<td class=n>{r.full_ms} ms<br><small>pour {r.audio_s} s d'audio "
            f"(×{r.rtf})</small></td>"
            f"<td>{html.escape(r.device)}<br><small>{vram}</small></td>"
            f"<td>{html.escape(r.size)}</td>"
            f"<td><small>{html.escape(r.license)}<br>{html.escape(r.source)}</small></td>"
            "</tr>"
        )
    absent = "".join(
        f"<li>{html.escape(c.label)} — {html.escape(c.size)}, {html.escape(c.license)}, "
        f"{html.escape(c.source)}</li>"
        for c in missing
    )
    page = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Voix de Profe — écoute comparative</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #222; max-width: 1200px; }}
table {{ border-collapse: collapse; width: 100%; }}
td, th {{ border-bottom: 1px solid #ddd; padding: .5rem; text-align: left; vertical-align: top; }}
td.n {{ text-align: right; white-space: nowrap; }}
blockquote {{ background: #f5f5f5; padding: .75rem 1rem; margin: 1rem 0; }}
small {{ color: #666; }}
</style></head><body>
<h1>Voix de Profe — écoute comparative</h1>
<p>La même réplique, dite par chaque voix :</p>
<blockquote lang="es">{html.escape(LINE)}</blockquote>
<p><b>1re phrase</b> : temps de synthèse de « {html.escape(sentences(LINE)[0])} » seule ; c'est
ce temps qui s'ajoute à l'attente avant que Profe parle. Médiane de plusieurs essais, après
chauffe, sur cette machine (d'autres programmes tournaient peut-être en même temps).</p>
<table><tr><th>Voix</th><th>Écouter</th><th>1re phrase</th><th>Réplique entière</th>
<th>Matériel</th><th>Taille</th><th>Licence / source</th></tr>
{"".join(rows)}</table>
{f"<h2>Voix non présentes sur le disque</h2><ul>{absent}</ul>" if absent else ""}
</body></html>
"""
    OUT.mkdir(exist_ok=True)
    path = OUT / "index.html"
    path.write_text(page, encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Banc d'écoute des voix de Profe")
    parser.add_argument("--only", help="ne garder que les voix dont la clé contient ce texte")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument(
        "--page-only",
        action="store_true",
        help="refaire seulement la page à partir de out/results.json, sans synthèse",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.page_only:
        saved = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
        known = {r["key"] for r in saved}
        missing = [c for c in CANDIDATES if c.key not in known and not c.present]
        print(f"Page d'écoute : {write_page([Result(**r) for r in saved], missing)}")
        return
    chosen = [c for c in CANDIDATES if not args.only or args.only in c.key]
    present = [c for c in chosen if c.present]
    missing = [c for c in chosen if not c.present]
    results = []
    for candidate in present:
        print(f"{candidate.label}…", flush=True)
        try:
            result = bench(candidate, args.repeat)
        except Exception as exc:  # une voix en échec ne bloque pas les autres
            result = Result(
                key=candidate.key,
                label=candidate.label,
                device=candidate.device,
                size=candidate.size,
                license=candidate.license,
                source=candidate.source,
                notes=candidate.notes,
                error=str(exc),
            )
        print(
            f"  1re phrase {result.first_sentence_ms} ms, réplique {result.full_ms} ms "
            f"pour {result.audio_s} s {result.error}",
            flush=True,
        )
        results.append(result)
    (OUT / "results.json").write_text(
        json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    page = write_page(results, missing)
    print(f"Page d'écoute : {page}")
    for c in missing:
        print(f"Absente : {c.label} ({c.size}, {c.source})")


if __name__ == "__main__":
    main()
