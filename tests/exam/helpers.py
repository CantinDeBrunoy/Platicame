"""Outils communs aux tests de l'examen : faux juge, simulation d'un examen complet."""

import asyncio
from collections.abc import Callable, Sequence

from app.exam.judge import JudgeRequest, JudgeResult
from app.exam.session import ExamConfig, ExamSession, ExamTurn
from app.exam.staircase import Verdict
from app.llm.ollama import FakeLLM

TEACHER_LINE = "Muy bien. ¿Y qué haces normalmente los fines de semana?"
STUDENT_LINE = "Los fines de semana juego al fútbol con mis amigos y después comemos juntos."


def teacher_llm(n: int = 400, text: str = TEACHER_LINE) -> FakeLLM:
    return FakeLLM([text] * n)


class ScriptedJudge:
    """Faux juge : renvoie toujours le même verdict, ou les verdicts d'une liste, dans l'ordre
    (puis `al_nivel`). Garde les requêtes reçues."""

    def __init__(self, verdicts: Verdict | Sequence[Verdict] = "al_nivel") -> None:
        self.verdicts = verdicts
        self.requests: list[JudgeRequest] = []

    async def judge(self, request: JudgeRequest) -> JudgeResult:
        self.requests.append(request)
        if isinstance(self.verdicts, str):
            verdict = self.verdicts
        else:
            index = len(self.requests) - 1
            verdict = self.verdicts[index] if index < len(self.verdicts) else "al_nivel"
        return JudgeResult(verdict, "test", "juez")  # type: ignore[arg-type]


class BlockingJudge:
    """Faux juge qui ne répond qu'après `release()` (pour vérifier qu'il ne bloque pas Profe)."""

    def __init__(self, verdict: Verdict = "por_encima") -> None:
        self.verdict = verdict
        self.event = asyncio.Event()
        self.requests: list[JudgeRequest] = []

    def release(self) -> None:
        self.event.set()

    async def judge(self, request: JudgeRequest) -> JudgeResult:
        self.requests.append(request)
        await self.event.wait()
        return JudgeResult(self.verdict, "test", "juez")


def make_session(
    *, judge=None, llm: FakeLLM | None = None, **config
) -> tuple[ExamSession, FakeLLM]:
    llm = llm or teacher_llm()
    config.setdefault("story_id", "a2_mercado")
    session = ExamSession(llm, ExamConfig(**config), judge=judge or ScriptedJudge())
    return session, llm


async def run_exam(
    session: ExamSession,
    reply: Callable[[ExamSession, int], str] | str = STUDENT_LINE,
    *,
    every: float = 30.0,
    start: float = 0.0,
    max_turns: int = 200,
) -> list[ExamTurn]:
    """Fait passer un examen complet : l'élève répond toutes les `every` secondes."""
    t = start
    turns = [await session.start(t)]
    for n in range(max_turns):
        if session.finished:
            break
        t += every
        text = reply(session, n) if callable(reply) else reply
        turn = await session.on_student_turn(text, t, start=t - 8)
        assert turn is not None
        turns.append(turn)
        await session.settle()
    return turns
