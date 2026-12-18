"""Mesure de la latence de l'appel : fin de la parole de l'élève → début de la réponse audio.

Le script joue le rôle de l'élève avec un vrai client WebRTC (aiortc) :
1. il génère, avec Kokoro (voix différente de celle de Profe), des phrases d'élève en
   espagnol, mises en cache dans <models_dir>/eval_audio ;
2. il lance le serveur vocal (scripts/run_voice.py --preload) sauf si --url est donné ;
3. il appelle Profe, attend la fin du salut, puis « dit » chaque phrase dans le micro
   virtuel et mesure, côté client, le temps entre le dernier échantillon de voix envoyé et
   le premier paquet audio non silencieux reçu ;
4. il relève aussi la latence mesurée par le serveur (LiveEvent `latency`), le pic de
   mémoire de la carte graphique (nvidia-smi) et les transcriptions.

Deux scénarios :
- `fluent` (défaut) : 12 phrases d'un seul souffle, pour la latence pure ;
- `hesitant` : 12 interventions d'un apprenant qui cherche ses mots (pauses de 0,8 à 2 s,
  « eh… », « euh… » français, une réponse d'un seul mot). On compte en plus les tours créés
  par le serveur pour chaque intervention (idéal : 1), les réponses de Profe pendant que
  l'élève parle encore, et le taux d'erreur de mots (WER) de la transcription.

Prérequis : groupe `voice` installé, modèles présents, Ollama lancé, verrou GPU pris.
Usage : python evals/voice_latency.py [--scenario hesitant] [--level B1.1] [--n 10]
        [--url http://127.0.0.1:7860]
"""

import argparse
import asyncio
import fractions
import json
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SAMPLE_RATE = 48000
FRAME_SAMPLES = 960  # 20 ms à 48 kHz
VOICE_RMS = 500  # seuil d'énergie (int16) au-delà duquel on considère qu'il y a de la voix
STUDENT_VOICE = "ef_dora"

# Phrases d'un élève francophone de niveau B1, avec quelques fautes typiques.
STUDENT_LINES = [
    "Hola, muy bien, gracias. Hoy trabajé mucho pero estoy contento.",
    "Ayer fui al mercado con mi hermana y compramos muchas frutas.",
    "Me gusta mucho los tacos, pero no como picante.",
    "El fin de semana pasado yo soy muy cansado porque no dormí bien.",
    "Quiero viajar a México el próximo año para practicar mi español.",
    "En mi trabajo, organizo el transporte de las mercancías.",
    "Cuando era niño, vivía en un pueblo pequeño cerca de Lyon.",
    "Creo que las redes sociales son útiles, pero a veces es peligroso.",
    "Si tendría más tiempo, aprendería a tocar la guitarra.",
    "No sé cómo se dice en español, es como una pequeña tienda de pan.",
    "Mi película favorita es una comedia francesa muy divertida.",
    "Bueno, tengo que irme. Muchas gracias por la conversación.",
]

# Interventions d'un apprenant francophone (B1) qui hésite. Une chaîne est un morceau dit
# d'un souffle ; un nombre est une pause en secondes. Les morceaux entre crochets sont des
# hésitations (« eh », « euh » français) : dites, mais absentes du texte de référence.
HESITANT_TURNS: list[list[str | float]] = [
    ["Sí, bueno...", 1.6, "hoy trabajé mucho", 0.9, "pero estoy contento."],
    ["Ayer fui al...", 1.8, "al mercado con mi hermana."],
    ["Me gusta mucho...", 1.4, "[eh...]", 1.2, "la comida mexicana."],
    ["Trabajo en la informática,", 1.4, "hago programas para...", 1.7, "para las tiendas."],
    ["No sé cómo se dice...", 2.0, "es como una pequeña tienda de pan."],
    ["Quiero viajar a México", 1.0, "el próximo año."],
    ["Mi semana fue...", 1.5, "[euh...]", 1.0, "un poco difícil porque tengo mucho trabajo."],
    ["Y...", 1.8, "los fines de semana juego al fútbol."],
    ["¿Y tú?"],
    ["Sí."],
    ["Creo que...", 1.6, "las redes sociales son útiles."],
    ["Bueno, tengo que irme.", 0.8, "Muchas gracias."],
]
FILLER_VOICES = {"eh": ("ef_dora", "es-419"), "euh": ("ff_siwis", "fr-fr")}


@dataclass
class TurnResult:
    sentence: str
    client_latency_ms: float | None = None
    server_latency_ms: float | None = None
    heard: str = ""
    reply: str = ""
    premature: bool = False  # Profe a parlé avant la fin de l'intervention


@dataclass
class RunResult:
    level: str
    scenario: str = "fluent"
    turns: list[TurnResult] = field(default_factory=list)
    gpu_peak_mib: int | None = None
    heard_all: list[str] = field(default_factory=list)  # tours de l'élève vus par le serveur
    segments_all: list[int] = field(default_factory=list)  # segments Whisper par tour serveur

    def latencies(self, attr: str) -> list[float]:
        return [getattr(t, attr) for t in self.turns if getattr(t, attr) is not None]


# -- préparation de l'audio ---------------------------------------------------------------


def scenario_turns(scenario: str) -> list[list[str | float]]:
    """Interventions du scénario (morceaux et pauses)."""
    if scenario == "hesitant":
        return HESITANT_TURNS
    return [[line] for line in STUDENT_LINES]


def reference_text(parts: list[str | float]) -> str:
    """Texte attendu d'une intervention : morceaux sans les hésitations ni les pauses."""
    return " ".join(p for p in parts if isinstance(p, str) and not p.startswith("["))


def student_audio(voice_settings, scenario: str = "fluent") -> list[np.ndarray]:
    """Renvoie les interventions de l'élève en int16 mono 48 kHz (cache sur disque)."""
    import hashlib

    import soundfile as sf

    cache = voice_settings.models_dir / "eval_audio"
    cache.mkdir(parents=True, exist_ok=True)
    kokoro = None

    def chunk(text: str) -> np.ndarray:
        nonlocal kokoro
        voice, lang = STUDENT_VOICE, "es-419"
        if text.startswith("["):
            text = text.strip("[]")
            voice, lang = FILLER_VOICES[text.rstrip(".")]
        key = hashlib.sha1(f"{voice}|{lang}|{text}".encode()).hexdigest()[:12]
        path = cache / f"chunk_{key}.wav"
        if not path.is_file():
            if kokoro is None:
                from app.voice.services import load_kokoro

                kokoro = load_kokoro(voice_settings)
            samples, rate = kokoro.create(text, voice=voice, lang=lang, speed=0.95)
            sf.write(path, _resample(samples, rate, SAMPLE_RATE), SAMPLE_RATE, subtype="PCM_16")
        data, rate = sf.read(path, dtype="int16")
        return data if rate == SAMPLE_RATE else _resample(data, rate, SAMPLE_RATE)

    clips = []
    for parts in scenario_turns(scenario):
        pieces = [
            np.zeros(int(p * SAMPLE_RATE), np.int16) if isinstance(p, float) else chunk(p)
            for p in parts
        ]
        clips.append(np.concatenate(pieces))
    return clips


_WORD_RE = re.compile(r"[a-zñ]+")


def _words(text: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c) or c == "\u0303")
    plain = unicodedata.normalize("NFC", plain)
    return [w for w in _WORD_RE.findall(plain) if w not in {"eh", "euh", "em", "mmm"}]


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Taux d'erreur de mots (distance d'édition / mots de la référence), sans accents."""
    ref, hyp = _words(reference), _words(hypothesis)
    row = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, row[0] = row[0], i
        for j, h in enumerate(hyp, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (r != h))
    return row[-1] / max(1, len(ref))


def _resample(samples: np.ndarray, rate: int, target: int) -> np.ndarray:
    is_int = np.issubdtype(samples.dtype, np.integer)
    samples = samples.astype(np.float32) / (32768.0 if is_int else 1.0)
    x_new = np.linspace(0, len(samples) - 1, int(len(samples) * target / rate))
    out = np.interp(x_new, np.arange(len(samples)), samples)
    return (np.clip(out, -1, 1) * 32767).astype(np.int16)


def last_voiced_sample(clip: np.ndarray) -> int:
    """Index du dernier échantillon de la dernière trame de 20 ms qui contient de la voix."""
    frames = len(clip) // FRAME_SAMPLES
    for k in range(frames - 1, -1, -1):
        chunk = clip[k * FRAME_SAMPLES : (k + 1) * FRAME_SAMPLES].astype(np.float32)
        if np.sqrt(np.mean(chunk**2)) > VOICE_RMS:
            return (k + 1) * FRAME_SAMPLES
    return len(clip)


# -- client WebRTC -----------------------------------------------------------------------


def make_mic_track():
    """Micro virtuel : envoie du silence, ou la phrase en cours, au rythme réel."""
    from aiortc.mediastreams import MediaStreamTrack
    from av import AudioFrame

    class MicTrack(MediaStreamTrack):
        kind = "audio"

        def __init__(self) -> None:
            super().__init__()
            self._pending = np.zeros(0, dtype=np.int16)
            self._voice_end_sample: int | None = None
            self._sent = 0
            self._start: float | None = None
            self.voice_end_time: float | None = None
            self.done = asyncio.Event()

        @property
        def speaking(self) -> bool:
            """Vrai tant que l'intervention en cours n'est pas entièrement envoyée."""
            return self.voice_end_time is None and self._voice_end_sample is not None

        def say(self, clip: np.ndarray) -> None:
            self.voice_end_time = None
            self.done.clear()
            self._voice_end_sample = self._sent + last_voiced_sample(clip)
            self._pending = clip.copy()

        async def recv(self):
            if self._start is None:
                self._start = time.monotonic()
            else:
                wait = self._start + self._sent / SAMPLE_RATE - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
            chunk = self._pending[:FRAME_SAMPLES]
            self._pending = self._pending[FRAME_SAMPLES:]
            if len(chunk) < FRAME_SAMPLES:
                chunk = np.concatenate([chunk, np.zeros(FRAME_SAMPLES - len(chunk), np.int16)])
            frame = AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = SAMPLE_RATE
            frame.pts = self._sent
            frame.time_base = fractions.Fraction(1, SAMPLE_RATE)
            self._sent += FRAME_SAMPLES
            end = self._voice_end_sample
            if end is not None and self._sent >= end and self.voice_end_time is None:
                # Heure de sortie du dernier échantillon de voix (trame envoyée maintenant).
                self.voice_end_time = time.monotonic()
                self.done.set()
            return frame

    return MicTrack()


class StudentCall:
    """Un appel vu de l'élève : micro virtuel, écoute du haut-parleur, messages RTVI."""

    def __init__(self) -> None:
        from aiortc import RTCPeerConnection

        self.pc = RTCPeerConnection()
        self.mic = make_mic_track()
        self.last_voice_rx: float | None = None  # dernière trame reçue avec de la voix
        self.first_voice_after: dict[float, float] = {}
        self.events: list[dict] = []
        self._watch_from: float | None = None
        self._first_voice: float | None = None
        self._tasks: list[asyncio.Task] = []
        self.premature = False  # Profe a parlé pendant l'intervention en cours

    async def connect(self, base_url: str, level: str) -> None:
        self.pc.addTransceiver(self.mic, direction="sendrecv")
        channel = self.pc.createDataChannel("rtvi", ordered=True)

        @self.pc.on("track")
        def on_track(track) -> None:
            if track.kind == "audio":
                self._tasks.append(asyncio.create_task(self._listen(track)))

        @channel.on("open")
        def on_open() -> None:
            channel.send(
                json.dumps(
                    {
                        "label": "rtvi-ai",
                        "type": "client-ready",
                        "id": "eval",
                        "data": {"version": "2.4.0", "about": {"library": "voice-latency-eval"}},
                    }
                )
            )
            self._tasks.append(asyncio.create_task(self._ping(channel)))

        @channel.on("message")
        def on_message(raw) -> None:
            try:
                msg = json.loads(raw)
            except (TypeError, ValueError):
                return
            if msg.get("label") == "rtvi-ai" and msg.get("type") == "server-message":
                self.events.append(msg["data"])

        await self.pc.setLocalDescription(await self.pc.createOffer())
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                f"{base_url}/api/offer",
                json={
                    "sdp": self.pc.localDescription.sdp,
                    "type": self.pc.localDescription.type,
                    "requestData": {"level": level, "name": "Cantin"},
                },
            )
            res.raise_for_status()
            answer = res.json()
        from aiortc import RTCSessionDescription

        await self.pc.setRemoteDescription(RTCSessionDescription(answer["sdp"], answer["type"]))

    async def _ping(self, channel) -> None:
        while True:
            if channel.readyState == "open":
                channel.send("ping")
            await asyncio.sleep(1)

    async def _listen(self, track) -> None:
        while True:
            try:
                frame = await track.recv()
            except Exception:
                return
            pcm = frame.to_ndarray().astype(np.float32).reshape(-1)
            if np.sqrt(np.mean(pcm**2)) > VOICE_RMS:
                now = time.monotonic()
                self.last_voice_rx = now
                if self.mic.speaking:
                    self.premature = True
                if self._watch_from is not None and self._first_voice is None:
                    self._first_voice = now

    async def wait_bot_silent(self, quiet_s: float = 2.0, timeout: float = 60.0) -> bool:
        """Attend que Profe ait parlé puis se soit tu pendant `quiet_s` secondes."""
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            last = self.last_voice_rx
            if last is not None and time.monotonic() - last >= quiet_s:
                return True
            await asyncio.sleep(0.05)
        return False

    async def say_and_measure(self, clip: np.ndarray, timeout: float = 20.0) -> float | None:
        """Dit la phrase et renvoie la latence (ms) jusqu'au premier son de Profe."""
        self._first_voice = None
        self._watch_from = None
        self.premature = False
        self.mic.say(clip)
        await self.mic.done.wait()
        self._watch_from = self.mic.voice_end_time
        start = time.monotonic()
        while self._first_voice is None and time.monotonic() - start < timeout:
            await asyncio.sleep(0.01)
        if self._first_voice is None:
            return None
        return (self._first_voice - self._watch_from) * 1000

    async def close(self) -> None:
        for task in self._tasks:
            task.cancel()
        await self.pc.close()


# -- orchestration -----------------------------------------------------------------------


async def gpu_sampler(stop: asyncio.Event, peaks: list[int]) -> None:
    """Relève la mémoire utilisée sur la carte graphique toutes les 0,5 s."""
    while not stop.is_set():
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout
            peaks.append(int(out.strip().splitlines()[0]))
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            pass
        await asyncio.sleep(0.5)


def start_server(port: int) -> subprocess.Popen:
    """Lance le serveur vocal (avec préchargement des modèles) dans un sous-processus."""
    return subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "run_voice.py"), "--port", str(port), "--preload"],
        cwd=ROOT,
    )


async def wait_server(url: str, timeout: float = 300.0) -> None:
    start = time.monotonic()
    async with httpx.AsyncClient(timeout=5) as client:
        while time.monotonic() - start < timeout:
            try:
                if (await client.get(f"{url}/voice/test")).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            await asyncio.sleep(1)
    raise TimeoutError(f"Le serveur vocal ne répond pas sur {url}")


def match_transcripts(events: list[dict], result: RunResult) -> None:
    """Associe à chaque tour ce que le serveur a entendu, répondu et mesuré."""
    finals = [e for e in events if e.get("type") == "transcript" and e.get("final")]
    users = [e["text"] for e in finals if e["speaker"] == "user"]
    result.heard_all = users
    segments: dict[int, int] = {}
    for e in events:
        if e.get("type") == "transcript" and e["speaker"] == "user" and not e.get("final"):
            segments[e["turnIndex"]] = segments.get(e["turnIndex"], 0) + 1
    result.segments_all = [segments[k] for k in sorted(segments)]
    teachers = [e["text"] for e in finals if e["speaker"] == "teacher"][1:]  # sans le salut
    server = [e["ms"] for e in events if e.get("type") == "latency"]
    for i, turn in enumerate(result.turns):
        turn.heard = users[i] if i < len(users) else ""
        turn.reply = teachers[i] if i < len(teachers) else ""
        turn.server_latency_ms = server[i] if i < len(server) else None


async def run(level: str, n: int, url: str, scenario: str = "fluent") -> RunResult:
    from app.voice.config import get_voice_settings

    clips = student_audio(get_voice_settings(), scenario)[:n]
    sentences = [reference_text(parts) for parts in scenario_turns(scenario)]
    result = RunResult(level=level, scenario=scenario)
    stop, peaks = asyncio.Event(), []
    sampler = asyncio.create_task(gpu_sampler(stop, peaks))
    call = StudentCall()
    try:
        await call.connect(url, level)
        if not await call.wait_bot_silent(quiet_s=2.0, timeout=90):
            raise RuntimeError("Profe n'a pas salué (aucun son reçu).")
        for i, (sentence, clip) in enumerate(zip(sentences, clips, strict=False)):
            latency = await call.say_and_measure(clip)
            result.turns.append(
                TurnResult(sentence=sentence, client_latency_ms=latency, premature=call.premature)
            )
            shown = f"{latency:.0f} ms" if latency is not None else "pas de réponse"
            cut = " (Profe a parlé avant la fin)" if call.premature else ""
            print(f"[{level}] tour {i + 1}/{len(clips)} : {shown}{cut}", flush=True)
            # Attente plus longue que la plus grande patience, pour ne pas couper Profe.
            await call.wait_bot_silent(quiet_s=3.0, timeout=60)
        await asyncio.sleep(1.0)
    finally:
        await call.close()
        stop.set()
        await sampler
    match_transcripts(call.events, result)
    result.gpu_peak_mib = max(peaks) if peaks else None
    return result


def summarize(result: RunResult) -> dict:
    client = result.latencies("client_latency_ms")
    server = result.latencies("server_latency_ms")

    def stats(values: list[float]) -> dict:
        if not values:
            return {}
        ordered = sorted(values)
        return {
            "median": round(statistics.median(ordered), 1),
            "p90": round(ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))], 1),
            "min": round(ordered[0], 1),
            "max": round(ordered[-1], 1),
            "n": len(ordered),
        }

    reference = " ".join(t.sentence for t in result.turns)
    return {
        "level": result.level,
        "scenario": result.scenario,
        "client_ms": stats(client),
        "server_ms": stats(server),
        "missed": sum(t.client_latency_ms is None for t in result.turns),
        "interventions": len(result.turns),
        "server_turns": len(result.heard_all),
        "premature_replies": sum(t.premature for t in result.turns),
        "segments_per_server_turn": (
            round(statistics.mean(result.segments_all), 2) if result.segments_all else None
        ),
        "wer": round(word_error_rate(reference, " ".join(result.heard_all)), 3),
        "gpu_peak_mib": result.gpu_peak_mib,
    }


async def main_async(args: argparse.Namespace) -> int:
    server = None
    url = args.url
    if url is None:
        url = f"http://127.0.0.1:{args.port}"
        server = start_server(args.port)
    try:
        await wait_server(url)
        summaries, details = [], []
        for level in args.level:
            result = await run(level, args.n, url, args.scenario)
            summaries.append(summarize(result))
            details.append(asdict(result))
            for turn in result.turns:
                print(f"  élève : {turn.sentence}")
            for heard in result.heard_all:
                print(f"  Whisper : {heard}")
    finally:
        if server is not None:
            server.terminate()
            server.wait(timeout=30)
    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).write_text(
            json.dumps({"summary": summaries, "details": details}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    medians = [s["client_ms"].get("median") for s in summaries if s["client_ms"]]
    return 0 if medians and max(medians) <= args.target_ms else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Latence fin de parole → réponse de Profe")
    parser.add_argument("--level", action="append", help="niveau (répétable), défaut B1.1")
    parser.add_argument("--scenario", choices=["fluent", "hesitant"], default="fluent")
    parser.add_argument("--n", type=int, default=len(STUDENT_LINES), help="nombre de phrases")
    parser.add_argument("--url", help="serveur vocal déjà lancé (sinon il est démarré)")
    parser.add_argument("--port", type=int, default=7861)
    parser.add_argument("--target-ms", type=float, default=1500.0)
    parser.add_argument("--out", help="fichier JSON pour les résultats détaillés")
    args = parser.parse_args()
    args.level = args.level or ["B1.1"]
    sys.exit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
