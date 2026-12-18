"""Orchestrateur de l'examen oral (examen de départ et examens de passage), sans voix.

C'est le code qui pilote l'examen, pas le LLM : il enchaîne les 5 épreuves (charla 3 min,
comprension 4 min, gramatica 5 min, rol 4 min, opinion 4 min), gère les minuteurs, l'escalier
adaptatif du niveau estimé, et remplit le prompt de l'examinateur à chaque tour.

Interface (pour T09, qui la branchera sur la chaîne vocale de T05). Tous les temps sont en
secondes sur une même horloge (par ex. `time.monotonic()` ou les secondes depuis le début de
l'appel), toujours passés par l'appelant : la session n'a pas d'horloge à elle.

    session = ExamSession(llm, ExamConfig(exam_type="placement", name="Léa"))
    turn = await session.start(now)                  # Profe ouvre l'examen
    turn = await session.on_student_turn(text, t)    # à chaque réplique finale de l'élève
    turn = await session.tick(now, student_speaking=False)  # régulièrement (ex. chaque seconde)
    session.on_teacher_done(t)                       # OBLIGATOIRE : la synthèse vocale a fini
    session.on_help_request()                        # bouton d'aide (compté, pas d'aide donnée)
    result = await session.finish(now)               # fin normale ou abandon (raccroché)
    report = await grade_exam_result(llm_eval, result, session_id=..., date=...)

`on_teacher_done` est obligatoire pour T09 : la session ne sait pas quand la synthèse vocale
finit de lire Profe. Sans cet appel, la fin de chaque tour est ESTIMÉE (2,5 mots par seconde),
et tout ce qui en dépend repose sur cette estimation : le délai de silence avant une relance,
l'attente de fin d'épreuve, les heures de fin des lignes de Profe dans la transcription (donc
les durées de parole notées par T04). Une synthèse plus lente que l'estimation ferait relancer
l'élève trop tôt, voire changer d'épreuve pendant que Profe parle encore.

Chaque tour renvoie un `ExamTurn` : le texte de Profe (à lire à voix haute), les événements
`ExamSectionEvent` à envoyer à l'interface (changement d'épreuve), et `finished` quand Profe
vient de dire la phrase de clôture (T09 peut alors raccrocher et appeler `finish`).

Règles de temps :
- une épreuve commence au tour de Profe qui l'ouvre ;
- quand il reste moins de `transition_margin_sec` (20 s) au moment où Profe doit parler, ce
  tour ferme l'épreuve en une phrase et ouvre la suivante : on ne change donc d'épreuve qu'à
  un tour de Profe, jamais au milieu d'une réplique de l'élève ;
- `tick` ne fait rien tant que l'élève parle ou que Profe parle encore. Après la fin du tour de
  Profe : si le temps de l'épreuve est écoulé et que l'élève ne parle pas depuis
  `end_wait_sec`, Profe passe à l'épreuve suivante ; si l'élève se tait depuis
  `silence_timeout_sec`, Profe relance (règle 7 du prompt) ;
- après l'épreuve `opinion`, Profe dit la phrase de clôture et l'examen est terminé.

Sortie du LLM : nettoyée (markdown, émojis, acotaciones) puis limitée à une seule question
(`textguard.QuestionGuard`, phrase par phrase, donc aussi en flux) ; au-delà de
`llm_timeout_sec` (30 s) ou en cas d'erreur, Profe dit la phrase de secours `fallo_tecnico`.

Escalier (examen de départ seulement) : après chaque tour de Profe qui répond à l'élève, le
juge classe la réplique de l'élève EN TÂCHE DE FOND (il ne retarde pas la réponse de Profe) ;
son verdict est appliqué au tour suivant. En compréhension, pas de juge LLM : 3 bonnes réponses
sur 3 font monter d'un cran, 0 sur 3 font descendre d'un cran. Deux silences de suite (relances
sans réponse) comptent comme un échec net. Examen de passage : pas d'escalier, tout au niveau
visé.
"""

import asyncio
import random
import re
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app.exam.bank import Story, choose_story, find_story, is_correct
from app.exam.judge import Judge, JudgeRequest, JudgeResult, LlmJudge, asks_repeat
from app.exam.prompt import (
    DEFAULT_ACCENT,
    SECTION_DURATIONS,
    SECTION_ORDER,
    phrase,
    phrase_variants,
    stage_direction,
    system_prompt,
)
from app.exam.staircase import Staircase, StepRecord, Verdict
from app.exam.textguard import QuestionGuard, one_question
from app.grading.metrics import TimedLine, tokenize
from app.grading.scoring import cefr_of, level_to_index
from app.llm.ollama import ChatMessage, LLMClient, LLMError
from app.shared.types import ExamSectionEvent, ExamSectionId, ExamType

# Options d'Ollama pour Profe. Le juge reprend le même `num_ctx` : un `num_ctx` différent pour
# le même modèle ferait recharger le modèle par Ollama à chaque alternance. 4096 comme le
# tuteur (T05) : le prompt d'un tour fait environ 2 500 jetons au plus, et la carte graphique
# n'a qu'environ 1 Go de marge pendant un appel (mesure de T05).
NUM_CTX = 4096
TEACHER_OPTIONS: dict[str, Any] = {"temperature": 0.6, "num_predict": 200, "num_ctx": NUM_CTX}
JUDGE_OPTIONS: dict[str, Any] = {"num_ctx": NUM_CTX}
TEACHER_WORDS_PER_SEC = 2.5  # débit de la synthèse vocale, pour estimer la fin d'un tour

ChunkSink = Callable[[str], Awaitable[None] | None]


class ExamStateError(RuntimeError):
    """Méthode appelée au mauvais moment (ex. réplique de l'élève avant `start`)."""


@dataclass
class ExamConfig:
    """Paramètres d'un examen.

    - placement : l'escalier part de `start_level` (A2.1 par défaut) ;
    - level_up : `target_level` (sous-niveau visé, ex. « B2.1 ») et `current_level` (niveau
      actuel de l'élève) sont obligatoires.
    `story_id` impose l'histoire de la compréhension (jeu de test) ; sinon elle est tirée au
    niveau estimé, en évitant `heard_stories`.
    """

    exam_type: ExamType = "placement"
    name: str = "estudiante"
    accent: str = DEFAULT_ACCENT
    start_level: str = "A2.1"
    target_level: str | None = None
    current_level: str | None = None
    model: str | None = None
    teacher_options: dict[str, Any] = field(default_factory=lambda: dict(TEACHER_OPTIONS))
    durations: dict[ExamSectionId, int] = field(default_factory=lambda: dict(SECTION_DURATIONS))
    transition_margin_sec: float = 20.0
    silence_timeout_sec: float = 15.0
    end_wait_sec: float = 4.0
    history_messages: int = 24
    llm_timeout_sec: float = 30.0  # au-delà, Profe dit la phrase de secours
    story_id: str | None = None
    heard_stories: Sequence[str] = ()
    seed: int | None = None

    def __post_init__(self) -> None:
        level_to_index(self.start_level)
        if self.exam_type == "level_up":
            if not self.target_level or not self.current_level:
                raise ValueError("Examen de passage : target_level et current_level requis.")
            level_to_index(self.target_level)
            level_to_index(self.current_level)


@dataclass
class ExamTurn:
    """Un tour de Profe."""

    text: str
    section: ExamSectionId
    remaining_sec: int
    events: list[ExamSectionEvent]
    finished: bool
    source: Literal["llm", "codigo"]
    line_index: int
    raw_text: str | None = None  # sortie brute du LLM, avant nettoyage et garde-fou


@dataclass
class ComprehensionAnswer:
    question_index: int
    answer: str  # vide si l'élève s'est tu
    correct: bool


@dataclass
class ComprehensionState:
    """Déroulé de l'épreuve de compréhension : histoire, questions posées, réponses."""

    story: Story
    next_question: int = 0
    pending: int | None = None  # question posée qui attend sa réponse
    repeated: bool = False
    answers: list[ComprehensionAnswer] = field(default_factory=list)
    judged: bool = False

    @property
    def asked(self) -> int:
        return self.next_question

    @property
    def hits(self) -> int:
        return sum(a.correct for a in self.answers)

    @property
    def questions_done(self) -> bool:
        return self.next_question >= len(self.story.preguntas) and self.pending is None

    def ask_next(self) -> str:
        """Texte de la question suivante (« Primera pregunta: … »)."""
        index = self.next_question
        self.pending, self.repeated = index, False
        self.next_question += 1
        intro = phrase(f"pregunta_{index + 1}")
        return f"{intro} {self.story.preguntas[index].pregunta}"

    def repeat(self) -> str:
        assert self.pending is not None
        self.repeated = True
        return f"{phrase('repetir_pregunta')} {self.story.preguntas[self.pending].pregunta}"

    def record(self, answer: str | None) -> Literal["free", "repeat", "answered"]:
        """Enregistre une réplique (None = silence). « repeat » : on repose la question (une
        seule fois) ; « answered » : réponse comptée (un silence après la répétition compte
        comme une réponse fausse) ; « free » : aucune question n'attendait de réponse."""
        if self.pending is None:
            return "free"
        wants_repeat = answer is None or asks_repeat(answer)
        if wants_repeat and not self.repeated:
            return "repeat"
        question = self.story.preguntas[self.pending]
        text = answer or ""
        self.answers.append(ComprehensionAnswer(self.pending, text, is_correct(text, question)))
        self.pending, self.repeated = None, False
        return "answered"


@dataclass
class ExamResult:
    """Sortie de l'orchestrateur, prête pour `app.grading.service.grade_exam` (voir
    `app.exam.report.grade_exam_result`). `sections[i]` est l'épreuve de `lines[i]`."""

    exam_type: ExamType
    lines: list[TimedLine]
    sections: list[ExamSectionId]
    completed: bool
    sections_reached: list[ExamSectionId]
    estimated_level: str  # niveau estimé final (lissé) ; en level_up, le niveau visé
    target_level: str | None
    current_level: str | None
    level_trace: list[StepRecord]
    story_id: str | None
    comprehension_answers: list[ComprehensionAnswer]
    comprehension_asked: int  # questions posées (pour information)
    help_requests: int
    started_at: float
    ended_at: float

    @property
    def duration_sec(self) -> int:
        return max(0, round(self.ended_at - self.started_at))

    @property
    def comprehension_hits(self) -> tuple[int, int] | None:
        """(bonnes réponses, questions qui ont reçu une réponse), ou None si aucune. Une
        question encore sans réponse quand l'épreuve se ferme (temps écoulé) ne compte pas
        comme fausse ; un silence après la répétition compte, lui, comme une réponse fausse."""
        if not self.comprehension_answers:
            return None
        hits = sum(a.correct for a in self.comprehension_answers)
        return hits, len(self.comprehension_answers)


@dataclass
class _PendingJudge:
    task: asyncio.Task[JudgeResult]
    request: JudgeRequest


_MARKUP_RE = re.compile(r"[*#_`~>|\[\]{}]")
_NON_BMP_RE = re.compile(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F]")
_LABEL_RE = re.compile(r"^\s*(profe|examinador)\s*:\s*", re.IGNORECASE)
_STAGE_RE = re.compile(r"\([^()]*\)")  # acotaciones : « (suena el teléfono) »
_QUOTES = "\"“”«»"


def clean_teacher_text(text: str) -> str:
    """Retire ce qui ne se lit pas à voix haute : markdown, émojis, étiquette « Profe: »,
    acotaciones entre parenthèses (interdites par la règle 10 du prompt) et guillemets autour
    de toute la réponse."""
    text = _STAGE_RE.sub(" ", text)
    text = _LABEL_RE.sub("", text)
    text = _NON_BMP_RE.sub("", _MARKUP_RE.sub("", text))
    text = re.sub(r"\s+", " ", text).strip()
    inner = text[1:-1]
    if len(text) > 1 and text[0] in _QUOTES and text[-1] in _QUOTES:
        if not any(q in inner for q in _QUOTES):  # « Hola » y « adiós » : on garde
            text = inner.strip()
    return text


class ExamSession:
    """Un examen en cours. Voir la docstring du module pour l'interface et les règles."""

    def __init__(
        self,
        llm: LLMClient,
        config: ExamConfig | None = None,
        *,
        judge: Judge | None = None,
        judge_llm: LLMClient | None = None,
    ) -> None:
        self.llm = llm
        self.config = config or ExamConfig()
        self.placement = self.config.exam_type == "placement"
        self.judge: Judge = judge or LlmJudge(
            judge_llm or llm, model=self.config.model, options=JUDGE_OPTIONS
        )
        self.staircase = Staircase(self.config.start_level)
        self._rng = random.Random(self.config.seed)
        self._lock = asyncio.Lock()
        self._lines: list[TimedLine] = []
        self._line_sections: list[ExamSectionId] = []
        self._messages: list[ChatMessage] = []  # historique de l'épreuve en cours
        self._pending: deque[_PendingJudge] = deque()
        self._section_index = 0
        self._section_start = 0.0
        self._started_at: float | None = None
        self._ended_at: float | None = None
        self._finished = False
        self._completed = False
        self._last_teacher_end = 0.0
        self._silences = 0
        self._ack_index = 0
        self._help_requests = 0
        self._comp: ComprehensionState | None = None
        self._last_raw: str | None = None

    # -- État -----------------------------------------------------------------------------

    @property
    def started(self) -> bool:
        return self._started_at is not None

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def section(self) -> ExamSectionId:
        return SECTION_ORDER[self._section_index]

    @property
    def lines(self) -> list[TimedLine]:
        return list(self._lines)

    @property
    def estimated_level(self) -> str:
        """Niveau utilisé pour adapter le langage de Profe (sous-niveau en placement, niveau
        CECR visé en level_up)."""
        if self.placement:
            return self.staircase.level
        return cefr_of(self.config.target_level or "")

    def remaining(self, now: float) -> float:
        """Secondes restantes dans l'épreuve en cours (négatif si dépassé)."""
        return self.config.durations[self.section] - (now - self._section_start)

    def section_event(self, now: float) -> ExamSectionEvent:
        """Événement de l'épreuve en cours, avec le temps restant (pour l'interface)."""
        remaining = max(0, int(self.remaining(now)))
        return ExamSectionEvent(section=self.section, remaining_sec=remaining)

    # -- Interface publique ---------------------------------------------------------------

    async def start(self, now: float, *, sink: ChunkSink | None = None) -> ExamTurn:
        """Ouvre l'examen : Profe salue et commence l'épreuve `charla`."""
        async with self._lock:
            if self.started:
                raise ExamStateError("L'examen a déjà commencé.")
            self._started_at = now
            self._section_start = now
            self._messages = [{"role": "user", "content": stage_direction("start")}]
            text, source = await self._llm_turn(now, sink=sink)
            return self._commit(text, now, source, events=[self.section_event(now)])

    async def on_student_turn(
        self,
        text: str,
        t: float,
        *,
        start: float | None = None,
        confidence: float | None = None,
        sink: ChunkSink | None = None,
    ) -> ExamTurn | None:
        """Réplique finale de l'élève (fin à `t`, début à `start` si connu). Renvoie le tour
        de Profe, ou None si l'examen est terminé. Une réplique vide compte comme un silence."""
        async with self._lock:
            if not self.started:
                raise ExamStateError("Appeler start() avant la première réplique de l'élève.")
            if self._finished:
                return None
            self._apply_ready_judges()
            text = text.strip()
            if not tokenize(text):
                return await self._silence_turn(t, sink)
            self._silences = 0
            index = self._add_line(
                TimedLine(speaker="user", text=text, start=start, end=t, confidence=confidence)
            )
            self._messages.append({"role": "user", "content": text})
            turn = await self._respond(t, student_text=text, sink=sink)
            self._schedule_judge(index)
            return turn

    async def tick(
        self, now: float, *, student_speaking: bool = False, sink: ChunkSink | None = None
    ) -> ExamTurn | None:
        """À appeler régulièrement. Renvoie un tour de Profe quand le temps de l'épreuve est
        écoulé ou que l'élève se tait trop longtemps ; None sinon."""
        async with self._lock:
            if not self.started or self._finished or student_speaking:
                return None
            self._apply_ready_judges()
            waited = now - self._last_teacher_end
            if waited < 0:
                return None  # Profe parle encore
            if self.remaining(now) <= 0 and waited >= self.config.end_wait_sec:
                return await self._transition(now, student_text=None, sink=sink)
            if waited >= self.config.silence_timeout_sec:
                return await self._silence_turn(now, sink)
            return None

    def on_teacher_done(self, t: float) -> None:
        """La synthèse vocale a fini de lire le dernier tour de Profe (à `t`). OBLIGATOIRE
        après chaque tour de Profe : sans cet appel, les minuteurs (relance après un silence,
        fin d'épreuve) et l'heure de fin de la ligne reposent sur une estimation du débit."""
        self._last_teacher_end = t
        for line in reversed(self._lines):
            if line.speaker == "teacher":
                if line.start is None or t >= line.start:
                    line.end = t
                break

    def on_help_request(self) -> None:
        """Appui sur le bouton d'aide : compté pour l'évaluateur, aucune aide n'est donnée."""
        self._help_requests += 1

    async def settle(self) -> None:
        """Attend la fin des jugements en cours et applique leurs verdicts (tests, fin)."""
        if self._pending:
            await asyncio.gather(*(p.task for p in self._pending), return_exceptions=True)
        self._apply_ready_judges()

    async def finish(self, now: float, *, judge_timeout_sec: float = 30.0) -> ExamResult:
        """Termine l'examen et renvoie le résultat. Si la clôture n'a pas encore été dite,
        l'examen est ABANDONNÉ (`completed=False`) et les jugements en cours sont annulés."""
        async with self._lock:
            if not self.started:
                raise ExamStateError("L'examen n'a pas commencé.")
            if not self._finished:
                self._finished, self._completed, self._ended_at = True, False, now
                for pending in self._pending:
                    pending.task.cancel()
                await asyncio.gather(*(p.task for p in self._pending), return_exceptions=True)
                self._pending.clear()
            else:
                try:
                    await asyncio.wait_for(self.settle(), judge_timeout_sec)
                except TimeoutError:
                    for pending in self._pending:
                        pending.task.cancel()
                    self._pending.clear()
            return self.result()

    def result(self) -> ExamResult:
        """Résultat (instantané si l'examen n'est pas fini)."""
        comp = self._comp
        return ExamResult(
            exam_type=self.config.exam_type,
            lines=[line.model_copy() for line in self._lines],
            sections=list(self._line_sections),
            completed=self._completed,
            sections_reached=list(SECTION_ORDER[: self._section_index + 1]),
            estimated_level=(
                self.staircase.final_level() if self.placement else self.config.target_level
            ),  # type: ignore[arg-type]
            target_level=self.config.target_level,
            current_level=self.config.current_level,
            level_trace=list(self.staircase.history),
            story_id=comp.story.id if comp else None,
            comprehension_answers=list(comp.answers) if comp else [],
            comprehension_asked=comp.asked if comp else 0,
            help_requests=self._help_requests,
            started_at=self._started_at or 0.0,
            ended_at=self._ended_at if self._ended_at is not None else self._last_teacher_end,
        )

    # -- Tours ----------------------------------------------------------------------------

    async def _silence_turn(self, now: float, sink: ChunkSink | None) -> ExamTurn:
        self._silences += 1
        if self.placement and self._silences >= 2 and self.section != "comprension":
            self.staircase.apply("por_debajo", source="silencio", reason="deux silences de suite")
            self._silences = 0
        self._messages.append({"role": "user", "content": stage_direction("silence")})
        return await self._respond(now, student_text=None, sink=sink)

    async def _respond(
        self, now: float, *, student_text: str | None, sink: ChunkSink | None
    ) -> ExamTurn:
        """Tour de Profe après une réplique de l'élève (ou un silence si `student_text` est
        None) : réponse dans l'épreuve en cours, ou changement d'épreuve si le temps finit."""
        outcome = None
        comp = self._comp if self.section == "comprension" else None
        if comp is not None:
            outcome = comp.record(student_text)
            if outcome == "answered" and comp.questions_done:
                self._judge_comprehension(comp)
        if self.remaining(now) <= self.config.transition_margin_sec:
            return await self._transition(now, student_text=student_text, sink=sink)
        if comp is not None and outcome == "repeat":
            return await self._fixed(comp.repeat(), now, sink)
        if comp is not None and outcome == "answered" and not comp.questions_done:
            return await self._fixed(f"{self._ack()} {comp.ask_next()}", now, sink)
        text, source = await self._llm_turn(now, sink=sink)
        return self._commit(text, now, source)

    async def _transition(
        self, now: float, *, student_text: str | None, sink: ChunkSink | None
    ) -> ExamTurn:
        """Ferme l'épreuve en cours et ouvre la suivante (ou clôt l'examen)."""
        previous = self.section
        if self._section_index == len(SECTION_ORDER) - 1:
            text = phrase("cierre_examen", nombre=self.config.name)
            await self._emit(sink, text)
            turn = self._commit(text, now, "codigo")
            turn.finished = True
            self._finished, self._completed, self._ended_at = True, True, now
            return turn
        self._section_index += 1
        self._section_start = now
        events = [self.section_event(now)]
        opening = student_text if student_text is not None else stage_direction("silence")
        self._messages = [{"role": "user", "content": opening}]
        if self.section == "comprension":
            self._comp = ComprehensionState(self._pick_story())
            text = " ".join(
                [
                    phrase("cierre_seccion"),
                    phrase("anuncio_historia"),
                    self._comp.story.texto,
                    self._comp.ask_next(),
                ]
            )
            await self._emit(sink, text)
            return self._commit(text, now, "codigo", events=events)
        text, source = await self._llm_turn(now, sink=sink, previous_section=previous)
        return self._commit(text, now, source, events=events)

    async def _fixed(self, text: str, now: float, sink: ChunkSink | None) -> ExamTurn:
        await self._emit(sink, text)
        return self._commit(text, now, "codigo")

    async def _llm_turn(
        self,
        now: float,
        *,
        sink: ChunkSink | None,
        previous_section: ExamSectionId | None = None,
    ) -> tuple[str, Literal["llm", "codigo"]]:
        """Appelle le LLM avec le prompt système du tour et l'historique de l'épreuve."""
        story = self._comp.story.texto if self._comp and self.section == "comprension" else None
        system = system_prompt(
            name=self.config.name,
            accent=self.config.accent,
            exam_type=self.config.exam_type,
            section=self.section,
            remaining_sec=int(self.config.durations[self.section] - (now - self._section_start)),
            estimated_level=self.estimated_level,
            target_level=None if self.placement else cefr_of(self.config.target_level or ""),
            story_text=story,
            previous_section=previous_section,
        )
        messages: list[ChatMessage] = [{"role": "system", "content": system}]
        messages += self._history()
        options = self.config.teacher_options
        student = next((ln.text for ln in reversed(self._lines) if ln.speaker == "user"), "")
        guard = QuestionGuard(student)
        emitted: list[str] = []

        async def say(sentences: list[str]) -> None:
            for sentence in sentences:
                cleaned = clean_teacher_text(sentence)
                if cleaned:
                    emitted.append(cleaned)
                    await self._emit(sink, cleaned + " ")

        pieces: list[str] = []
        try:
            async with asyncio.timeout(self.config.llm_timeout_sec):
                if sink is None:
                    pieces.append(
                        await self.llm.chat(messages, model=self.config.model, options=options)
                    )
                else:
                    # En flux : phrase par phrase, après nettoyage et garde-fou des questions.
                    async for piece in self.llm.chat_stream(
                        messages, model=self.config.model, options=options
                    ):
                        pieces.append(piece)
                        await say(guard.feed(piece))
                    await say(guard.flush())
        except (LLMError, TimeoutError):
            if emitted:  # coupé en plein flux : on garde ce qui a déjà été dit
                self._last_raw = "".join(pieces)
                return " ".join(emitted), "llm"
            return await self._fallback(sink), "codigo"
        self._last_raw = "".join(pieces)
        if sink is None:
            text = one_question(clean_teacher_text(self._last_raw), student)
        else:
            text = " ".join(emitted)
        if not text:
            return await self._fallback(sink), "codigo"
        return text, "llm"

    async def _fallback(self, sink: ChunkSink | None) -> str:
        """Phrase de secours quand le LLM ne répond pas (erreur, délai dépassé, texte vide)."""
        text = phrase("fallo_tecnico")
        await self._emit(sink, text)
        return text

    def _history(self) -> list[ChatMessage]:
        """Historique envoyé au LLM : les 2 premiers messages de l'épreuve (consigne, mise en
        situation du jeu de rôle…) puis les `history_messages` derniers."""
        keep = self.config.history_messages
        if len(self._messages) <= 2 + keep:
            return list(self._messages)
        return self._messages[:2] + self._messages[-keep:]

    def _commit(
        self,
        text: str,
        now: float,
        source: Literal["llm", "codigo"],
        *,
        events: list[ExamSectionEvent] | None = None,
    ) -> ExamTurn:
        """Enregistre le tour de Profe dans la transcription et l'historique."""
        words = len(text.split())
        end = now + max(1.5, words / TEACHER_WORDS_PER_SEC)
        index = self._add_line(TimedLine(speaker="teacher", text=text, start=now, end=end))
        self._messages.append({"role": "assistant", "content": text})
        self._last_teacher_end = end
        raw, self._last_raw = self._last_raw, None
        return ExamTurn(
            text=text,
            section=self.section,
            remaining_sec=max(0, int(self.remaining(now))),
            events=events or [],
            finished=False,
            source=source,
            line_index=index,
            raw_text=raw if source == "llm" else None,
        )

    def _add_line(self, line: TimedLine) -> int:
        self._lines.append(line)
        self._line_sections.append(self.section)
        return len(self._lines) - 1

    def _ack(self) -> str:
        variants = phrase_variants("acuse")
        text = variants[self._ack_index % len(variants)]
        self._ack_index += 1
        return text

    @staticmethod
    async def _emit(sink: ChunkSink | None, text: str) -> None:
        if sink is None:
            return
        result = sink(text)
        if asyncio.iscoroutine(result):
            await result

    def _pick_story(self) -> Story:
        if self.config.story_id:
            return find_story(self.config.story_id)
        return choose_story(self.estimated_level, self._rng, exclude=self.config.heard_stories)

    # -- Escalier -------------------------------------------------------------------------

    def _schedule_judge(self, student_index: int) -> None:
        """Lance le juge en tâche de fond sur la réplique `student_index` (placement, hors
        compréhension). Son verdict sera appliqué au tour suivant."""
        if not self.placement or self._line_sections[student_index] == "comprension":
            return
        question = next(
            (
                line.text
                for line in reversed(self._lines[:student_index])
                if line.speaker == "teacher"
            ),
            "",
        )
        request = JudgeRequest(
            level=self.staircase.level,
            section=self._line_sections[student_index],
            question=question,
            answer=self._lines[student_index].text,
            turn_index=student_index,
        )
        task = asyncio.create_task(self.judge.judge(request))
        self._pending.append(_PendingJudge(task, request))

    def _apply_ready_judges(self) -> None:
        """Applique, dans l'ordre, les verdicts déjà rendus (sans jamais attendre)."""
        while self._pending and self._pending[0].task.done():
            pending = self._pending.popleft()
            if pending.task.cancelled() or pending.task.exception() is not None:
                continue
            result = pending.task.result()
            self.staircase.apply(
                result.verdict,
                turn_index=pending.request.turn_index,
                source=result.source,
                reason=result.reason,
            )

    def _judge_comprehension(self, comp: ComprehensionState) -> None:
        """Verdict de l'épreuve de compréhension, en code : 3/3 → monte, 0/3 → descend."""
        if comp.judged or not self.placement:
            return
        comp.judged = True
        total = len(comp.story.preguntas)
        verdict: Verdict = "al_nivel"
        if comp.hits == total:
            verdict = "por_encima"
        elif comp.hits == 0:
            verdict = "por_debajo"
        self.staircase.apply(
            verdict,
            source="comprension",
            reason=f"{comp.hits}/{total} réponses justes ({comp.story.id})",
        )
