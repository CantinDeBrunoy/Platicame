"""Tests de l'orchestrateur d'examen (FakeLLM, horloge simulée, faux juge)."""

import asyncio

import pytest

from app.exam.bank import find_story
from app.exam.prompt import SECTION_ORDER, phrase
from app.exam.session import ExamConfig, ExamSession, ExamStateError, clean_teacher_text
from app.llm.ollama import FakeLLM, LLMError
from tests.exam.helpers import (
    STUDENT_LINE,
    BlockingJudge,
    ScriptedJudge,
    make_session,
    run_exam,
    teacher_llm,
)


def system_of(call: dict) -> str:
    return call["messages"][0]["content"]


# --- ordre des épreuves, minuteurs ----------------------------------------------------------


async def test_sections_in_order_with_their_timers() -> None:
    session, llm = make_session()
    turns = await run_exam(session)
    events = [e for turn in turns for e in turn.events]
    assert [e.section for e in events] == list(SECTION_ORDER)
    assert [e.remaining_sec for e in events] == [180, 240, 300, 240, 240]
    # Changement à 180 s (charla), puis +240, +300, +240 ; clôture après opinion (+240).
    switch_times = [session.lines[t.line_index].start for t in turns if t.events]
    assert switch_times == [0, 180, 420, 720, 960]
    assert turns[-1].finished and session.finished
    assert turns[-1].text == phrase("cierre_examen", nombre="estudiante")
    assert session.lines[-1].start == 1200  # environ 20 minutes
    result = await session.finish(1210)
    assert result.completed
    assert result.sections_reached == list(SECTION_ORDER)
    assert result.duration_sec == 1200
    # Chaque appel au LLM porte le prompt de l'épreuve en cours.
    sections_seen = {
        s for call in llm.calls for s in SECTION_ORDER if f"SECCIÓN ACTUAL: {s}" in system_of(call)
    }
    assert sections_seen == {"charla", "comprension", "gramatica", "rol", "opinion"}


async def test_section_changes_when_less_than_margin_remains() -> None:
    session, _ = make_session()
    await session.start(0)
    turn = await session.on_student_turn(STUDENT_LINE, 159)  # il reste 21 s
    assert not turn.events and turn.section == "charla"
    turn = await session.on_student_turn(STUDENT_LINE, 161)  # il reste 19 s
    assert [e.section for e in turn.events] == ["comprension"]
    # La réplique de l'élève reste dans l'épreuve qu'il était en train de passer ; le tour de
    # Profe qui ferme et ouvre appartient à la nouvelle épreuve.
    result = session.result()
    assert result.sections[-2:] == ["charla", "comprension"]
    assert result.lines[-2].speaker == "user"


async def test_transition_prompt_names_previous_section() -> None:
    session, llm = make_session()
    await run_exam(session)
    transitions = [c for c in llm.calls if "CAMBIO DE SECCIÓN" in system_of(c)]
    # comprension s'ouvre en code ; gramatica, rol et opinion par le LLM.
    assert [s for c in transitions for s in SECTION_ORDER if f"SECCIÓN ACTUAL: {s}" in
            system_of(c)] == ["gramatica", "rol", "opinion"]  # fmt: skip
    assert "sección anterior (comprension)" in system_of(transitions[0])


async def test_tick_never_switches_while_student_speaks() -> None:
    session, _ = make_session()
    await session.start(0)
    await session.on_student_turn(STUDENT_LINE, 150)
    # Temps écoulé, mais l'élève parle : rien.
    assert await session.tick(200, student_speaking=True) is None
    assert session.section == "charla"
    # L'élève finit sa phrase : c'est le tour de Profe qui change d'épreuve.
    turn = await session.on_student_turn("Y también me gusta leer novelas policiacas.", 205)
    assert [e.section for e in turn.events] == ["comprension"]


async def test_tick_closes_section_when_time_is_up_and_student_is_quiet() -> None:
    session, _ = make_session()
    await session.start(0)
    first = await session.on_student_turn(STUDENT_LINE, 155)  # il reste 25 s
    assert await session.tick(session.lines[first.line_index].end - 0.5) is None  # Profe parle
    session.on_teacher_done(178.0)
    assert await session.tick(179.0) is None  # temps pas encore écoulé
    assert await session.tick(181.0) is None  # écoulé, mais on laisse 4 s à l'élève
    turn = await session.tick(182.0)
    assert turn is not None and [e.section for e in turn.events] == ["comprension"]
    assert session.result().sections == ["charla", "charla", "charla", "comprension"]


async def test_on_teacher_done_sets_end_and_silence_clock() -> None:
    session, _ = make_session()
    turn = await session.start(0)
    session.on_teacher_done(12.0)
    assert session.lines[turn.line_index].end == 12.0
    assert await session.tick(26.0) is None
    relaunch = await session.tick(27.0)  # 15 s de silence
    assert relaunch is not None and relaunch.section == "charla"


async def test_timers_rely_on_an_estimate_without_on_teacher_done() -> None:
    # Pourquoi `on_teacher_done` est obligatoire pour T09 : sans lui, la fin du tour est
    # estimée, et une synthèse plus lente ferait relancer l'élève pendant que Profe parle.
    assert "OBLIGATOIRE" in (ExamSession.on_teacher_done.__doc__ or "")
    estimated, _ = make_session()
    turn = await estimated.start(0)
    estimated_end = estimated.lines[turn.line_index].end
    assert await estimated.tick(estimated_end + 15) is not None  # relance sur l'estimation
    real, _ = make_session()
    turn = await real.start(0)
    real.on_teacher_done(estimated_end + 10)  # la voix a fini 10 s plus tard que l'estimation
    assert await real.tick(estimated_end + 15) is None
    assert await real.tick(estimated_end + 25) is not None


# --- escalier -------------------------------------------------------------------------------


async def test_staircase_climbs_while_student_succeeds() -> None:
    session, _ = make_session(judge=ScriptedJudge(["por_encima"] * 3))
    await session.start(0)
    for t in (30, 60, 90):
        await session.on_student_turn(STUDENT_LINE, t)
        await session.settle()
    assert session.staircase.level == "B1.2"  # A2.1 + 3 crans


async def test_staircase_goes_down_one_step_on_clear_failure() -> None:
    session, _ = make_session(judge=ScriptedJudge(["por_encima", "por_encima", "por_debajo"]))
    await session.start(0)
    for t in (30, 60, 90):
        await session.on_student_turn(STUDENT_LINE, t)
        await session.settle()
    assert [r.after for r in session.staircase.history] == ["A2.2", "B1.1", "A2.2"]


async def test_staircase_stays_between_a1_1_and_c2_2() -> None:
    up, _ = make_session(judge=ScriptedJudge("por_encima"))
    await run_exam(up, every=20)
    assert up.staircase.level == "C2.2"
    assert max(r.after for r in up.staircase.history) == "C2.2"
    down, _ = make_session(judge=ScriptedJudge("por_debajo"))
    await run_exam(down, every=20)
    assert down.staircase.level == "A1.1"
    result = await down.finish(5000)
    assert result.estimated_level == "A1.1"


async def test_judge_runs_in_background_and_applies_next_turn() -> None:
    judge = BlockingJudge("por_encima")
    session, llm = make_session(judge=judge)
    await session.start(0)
    turn = await session.on_student_turn(STUDENT_LINE, 30)  # le juge est bloqué…
    assert turn.text  # … et Profe a répondu quand même
    await asyncio.sleep(0)  # laisse la tâche de fond démarrer
    assert len(judge.requests) == 1 and judge.requests[0].level == "A2.1"
    assert judge.requests[0].question == session.lines[0].text
    await session.on_student_turn(STUDENT_LINE, 60)
    assert session.staircase.level == "A2.1"  # verdict pas encore rendu : on n'attend pas
    judge.release()
    await session.settle()
    assert session.staircase.level == "B1.1"  # deux verdicts « por_encima »
    # Le niveau mis à jour est pris au tour suivant, dans le prompt.
    await session.on_student_turn(STUDENT_LINE, 90)
    assert "nivel estimado actual: B1.1" in system_of(llm.calls[-1])


async def test_level_up_has_no_staircase() -> None:
    judge = ScriptedJudge("por_debajo")
    session, llm = make_session(
        judge=judge,
        exam_type="level_up",
        target_level="B2.1",
        current_level="B1.2",
        story_id=None,
        seed=3,
    )
    await run_exam(session)
    assert judge.requests == []
    assert session.staircase.history == []
    assert all("EXAMEN DE PASO AL NIVEL B2" in system_of(c) for c in llm.calls)
    assert all("nivel estimado actual: B2." in system_of(c) for c in llm.calls)
    result = await session.finish(1300)
    assert result.estimated_level == "B2.1"
    assert find_story(result.story_id).nivel == "B2"  # histoire au niveau visé


def test_level_up_requires_levels() -> None:
    with pytest.raises(ValueError):
        ExamConfig(exam_type="level_up", target_level="B2.1")
    with pytest.raises(ValueError):
        ExamConfig(start_level="D1.1")


# --- compréhension --------------------------------------------------------------------------


async def test_comprehension_story_questions_and_hits() -> None:
    judge = ScriptedJudge("al_nivel")
    session, _ = make_session(judge=judge)
    story = find_story("a2_mercado")
    await session.start(0)
    opening = await session.on_student_turn(STUDENT_LINE, 170)
    assert opening.source == "codigo" and opening.section == "comprension"
    assert story.texto in opening.text
    assert opening.text.endswith(story.preguntas[0].pregunta)
    # Demande de répétition : la question est reposée une fois, sans être comptée.
    again = await session.on_student_turn("Perdón, no entiendo. ¿Puede repetir?", 200)
    assert again.text == f"{phrase('repetir_pregunta')} {story.preguntas[0].pregunta}"
    second = await session.on_student_turn("Fue con su abuelo.", 215)
    assert second.text.endswith(story.preguntas[1].pregunta)
    third = await session.on_student_turn("Porque estaban muy caras.", 230)
    assert third.text.endswith(story.preguntas[2].pregunta)
    follow = await session.on_student_turn("Muy feliz, lloró de alegría.", 245)
    assert follow.source == "llm"
    result = session.result()
    assert result.comprehension_hits == (3, 3)
    assert result.story_id == "a2_mercado"
    # Pas de juge LLM en compréhension ; 3/3 fait monter d'un cran.
    assert all(r.section != "comprension" for r in judge.requests)
    assert session.staircase.history[-1].source == "comprension"
    assert session.staircase.history[-1].verdict == "por_encima"


async def test_comprehension_follow_up_prompt_contains_story() -> None:
    session, llm = make_session()
    await session.start(0)
    await session.on_student_turn(STUDENT_LINE, 170)
    for t in (200, 230, 260):
        await session.on_student_turn("No sé.", t)
    await session.on_student_turn("No sé, la verdad.", 290)
    assert find_story("a2_mercado").texto in system_of(llm.calls[-1])
    result = session.result()
    assert result.comprehension_hits == (0, 3)
    assert session.staircase.history[-1].verdict == "por_debajo"


async def test_comprehension_silence_repeats_then_counts_as_wrong() -> None:
    session, _ = make_session()
    await session.start(0)
    opening = await session.on_student_turn(STUDENT_LINE, 170)
    end = session.lines[opening.line_index].end
    repeat = await session.tick(end + 15)
    assert repeat.text.startswith(phrase("repetir_pregunta"))
    nxt = await session.tick(session.lines[repeat.line_index].end + 15)
    assert "Segunda pregunta" in nxt.text
    assert session.result().comprehension_answers[0].answer == ""
    # La 2e question est posée mais sans réponse : elle ne compte pas encore.
    assert session.result().comprehension_asked == 2
    assert session.result().comprehension_hits == (0, 1)


async def test_unanswered_question_at_section_end_is_not_counted_as_wrong() -> None:
    session, _ = make_session()
    story = find_story("a2_mercado")
    await session.start(0)
    await session.on_student_turn(STUDENT_LINE, 170)  # ouvre la compréhension, pose Q1
    second = await session.on_student_turn("Con su abuelo.", 200)  # juste, pose Q2
    assert second.text.endswith(story.preguntas[1].pregunta)
    # Le temps de l'épreuve finit pendant que Q2 attend sa réponse : Profe change d'épreuve.
    turn = await session.tick(170 + 240 + 5)
    assert turn is not None and turn.section == "gramatica"
    result = session.result()
    assert result.comprehension_asked == 2
    assert result.comprehension_hits == (1, 1)  # Q2 ne compte pas comme fausse


# --- élève muet, abandon --------------------------------------------------------------------


async def test_mute_student_exam_still_runs_to_the_end() -> None:
    session, llm = make_session(llm=teacher_llm(600))
    await session.start(0)
    t = 0.0
    while not session.finished and t < 3000:
        t += 1
        await session.tick(t)
    assert session.finished
    result = await session.finish(t)
    assert result.completed
    assert result.sections_reached == list(SECTION_ORDER)
    assert all(line.speaker == "teacher" for line in result.lines)
    # Deux silences de suite = un échec net : l'escalier descend jusqu'au plancher.
    assert result.estimated_level == "A1.1"
    assert any(r.source == "silencio" for r in result.level_trace)
    # Les relances passent l'indication de silence au LLM, jamais dans la transcription.
    assert any(c["messages"][-1]["content"] == "(El candidato no contesta.)" for c in llm.calls)
    assert result.comprehension_hits == (0, 3)


async def test_empty_student_turn_is_a_silence() -> None:
    session, llm = make_session()
    await session.start(0)
    turn = await session.on_student_turn("   ", 20)
    assert turn is not None
    assert [line.speaker for line in session.lines] == ["teacher", "teacher"]


async def test_abandon_mid_exam() -> None:
    judge = BlockingJudge()
    session, _ = make_session(judge=judge)
    await session.start(0)
    await session.on_student_turn(STUDENT_LINE, 30)
    await session.on_student_turn(STUDENT_LINE, 170)  # entre en compréhension
    await session.on_student_turn(STUDENT_LINE, 200)
    result = await session.finish(210)
    assert not result.completed
    assert result.sections_reached == ["charla", "comprension", ]
    assert result.ended_at == 210 and result.duration_sec == 210
    assert session.finished
    assert await session.on_student_turn(STUDENT_LINE, 220) is None
    assert await session.tick(400) is None
    # Le jugement bloqué a été annulé, pas appliqué.
    assert result.level_trace == [] or all(r.source != "juez" for r in result.level_trace)


async def test_methods_called_at_the_wrong_time() -> None:
    session, _ = make_session()
    with pytest.raises(ExamStateError):
        await session.on_student_turn("Hola", 1)
    with pytest.raises(ExamStateError):
        await session.finish(1)
    assert await session.tick(1) is None
    await session.start(0)
    with pytest.raises(ExamStateError):
        await session.start(1)


# --- LLM : prompt, flux, erreurs ------------------------------------------------------------


async def test_no_placeholder_left_in_any_prompt_sent() -> None:
    session, llm = make_session(name="Léa", accent="mexicano")
    await run_exam(session)
    level_up, llm2 = make_session(exam_type="level_up", target_level="C1.1",
                                  current_level="B2.2")  # fmt: skip
    await run_exam(level_up)
    for call in llm.calls + llm2.calls:
        for message in call["messages"]:
            assert "{{" not in message["content"] and "}}" not in message["content"]
        assert "Léa" in system_of(call) or "estudiante" in system_of(call)
    assert "acento y léxico de mexicano" in system_of(llm.calls[0])
    assert all(c["options"]["num_ctx"] == 4096 for c in llm.calls)


async def test_history_keeps_section_opening_and_recent_messages() -> None:
    session, llm = make_session(history_messages=4)
    await session.start(0)
    for t in range(10, 120, 10):
        await session.on_student_turn(f"Respuesta número {t}.", t)
    messages = llm.calls[-1]["messages"]
    assert messages[1]["content"] == "(El candidato está en la línea. Empieza el examen.)"
    assert len(messages) == 1 + 2 + 4
    assert messages[-1]["content"] == "Respuesta número 110."


async def test_streaming_sink_receives_the_text() -> None:
    session, _ = make_session(llm=FakeLLM(["Hola, soy Profe. ¿Cómo te llamas?"]))
    chunks: list[str] = []
    turn = await session.start(0, sink=chunks.append)
    assert chunks == ["Hola, soy Profe. ", "¿Cómo te llamas? "]  # phrase par phrase
    assert turn.text == "Hola, soy Profe. ¿Cómo te llamas?"

    async def async_sink(piece: str) -> None:
        chunks.append(piece)

    chunks.clear()
    await session.on_student_turn(STUDENT_LINE, 170, sink=async_sink)  # histoire, en code
    assert "".join(chunks) == session.lines[-1].text


async def test_llm_failure_gives_a_neutral_fallback() -> None:
    class BrokenLLM(FakeLLM):
        async def chat(self, *args, **kwargs):
            raise LLMError("Ollama est arrêté")

    session = ExamSession(BrokenLLM(), ExamConfig(), judge=ScriptedJudge())
    turn = await session.start(0)
    assert turn.text == phrase("fallo_tecnico") and turn.source == "codigo"


async def test_llm_output_is_limited_to_one_question() -> None:
    raw = "Mucho gusto, Julien. De Lyon, ¿verdad? ¿Fútbol? ¿Y a qué te dedicas? ¿Estudias?"
    session, _ = make_session(llm=FakeLLM([raw, raw]))
    turn = await session.start(0)
    assert turn.text == "Mucho gusto, Julien. De Lyon. ¿Y a qué te dedicas?"
    assert turn.raw_text == raw
    chunks: list[str] = []
    streamed = await session.on_student_turn(STUDENT_LINE, 30, sink=chunks.append)
    assert streamed.text == turn.text
    assert "".join(chunks).strip() == turn.text


async def test_llm_timeout_gives_the_fallback() -> None:
    class SlowLLM(FakeLLM):
        async def chat(self, *args, **kwargs):
            await asyncio.sleep(5)
            return "¿Hola?"

    session = ExamSession(SlowLLM(), ExamConfig(llm_timeout_sec=0.05), judge=ScriptedJudge())
    turn = await session.start(0)
    assert turn.text == phrase("fallo_tecnico") and turn.raw_text is None


def test_clean_teacher_text() -> None:
    assert clean_teacher_text("Profe: **Hola** 😊  ¿qué tal?\n") == "Hola ¿qué tal?"
    assert clean_teacher_text("# Título\n- uno") == "Título - uno"
    assert clean_teacher_text("(Suena el teléfono, con voz cálida) Buenas tardes, Alex.") == (
        "Buenas tardes, Alex."
    )
    assert clean_teacher_text('"Mucho gusto. ¿De dónde eres?"') == "Mucho gusto. ¿De dónde eres?"
    assert clean_teacher_text("«Hola» y «adiós»") == "«Hola» y «adiós»"
