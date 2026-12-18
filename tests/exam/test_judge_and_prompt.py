"""Tests du juge de l'escalier, de l'escalier seul et de l'assemblage du prompt."""

import asyncio
import json
from typing import get_args

import pytest

from app.exam.judge import (
    JUDGE_SCHEMA,
    JudgeOutput,
    JudgeRequest,
    LlmJudge,
    code_verdict,
    indicators,
    verdict_from_output,
)
from app.exam.prompt import (
    DEFAULT_ACCENT,
    SECTION_ORDER,
    judge_prompt,
    phrase,
    phrase_variants,
    stage_direction,
    system_prompt,
)
from app.exam.staircase import Staircase
from app.llm.ollama import FakeLLM
from app.shared.types import ExamSectionId


def request(answer: str, level: str = "B1.1") -> JudgeRequest:
    return JudgeRequest(level=level, section="gramatica", question="¿Qué hiciste ayer?",
                        answer=answer, turn_index=3)  # fmt: skip


# --- juge -----------------------------------------------------------------------------------


def test_code_verdicts() -> None:
    assert code_verdict("Sí, claro").verdict == "sin_datos"
    assert code_verdict("").verdict == "sin_datos"
    french = code_verdict("Je ne sais pas comment on dit ça, désolé")
    assert french.verdict == "por_debajo" and french.source == "codigo"
    assert code_verdict("Ayer fui al cine con mi hermana y vimos una película") is None


def test_indicators() -> None:
    ind = indicators("Ayer fui al cine. ¿Cómo se dice « séance » ?")
    assert ind["palabras"] == 8
    assert "preterito_indefinido" in ind["tiempos_verbales"]
    assert ind["pide_ayuda"] is True and ind["pide_repeticion"] is False
    assert indicators("No entiendo, ¿puede repetir?")["pide_repeticion"] is True


def output(level: str, evidence: str = "alta", failure: bool = False) -> dict:
    return {"nivel_mostrado": level, "evidencia": evidence, "fracaso": failure, "motivo": "m"}


@pytest.mark.parametrize(
    ("shown", "evidence", "failure", "expected"),
    [
        ("B1.2", "alta", False, "por_encima"),
        ("C1.1", "alta", False, "por_encima"),  # un seul cran, même si le saut est grand
        ("B1.1", "alta", False, "al_nivel"),
        ("A2.2", "alta", False, "al_nivel"),  # un sous-niveau en dessous : pas d'échec net
        ("A2.1", "alta", False, "por_debajo"),
        ("C2.2", "baja", False, "sin_datos"),
        ("C2.2", "alta", True, "por_debajo"),
    ],
)
def test_verdict_from_output(shown, evidence, failure, expected) -> None:
    out = JudgeOutput.model_validate(output(shown, evidence, failure))
    assert verdict_from_output(out, "B1.1") == expected


async def test_llm_judge_sends_schema_and_parses_verdict() -> None:
    llm = FakeLLM([output("B1.2")])
    judge = LlmJudge(llm, model="gemma3:12b", options={"num_ctx": 4096})
    result = await judge.judge(request("Ayer fui al cine con mi hermana y vimos una película"))
    assert (result.verdict, result.source, result.shown_level) == ("por_encima", "juez", "B1.2")
    call = llm.calls[0]
    assert call["method"] == "chat_json" and call["model"] == "gemma3:12b"
    assert call["options"] == {"temperature": 0.0, "num_predict": 120, "num_ctx": 4096}
    assert call["output_model"] is JudgeOutput
    system = call["messages"][0]["content"]
    assert "B1.1" not in system.split("Rasgos")[0]  # le niveau courant n'est pas donné
    assert "«Ayer fui al cine con mi hermana y vimos una película»" in system
    assert '"palabras": 11' in system
    assert "{{" not in system


async def test_llm_judge_skips_llm_for_code_verdicts_and_survives_errors() -> None:
    llm = FakeLLM([])  # aucune réponse : toute requête au LLM échouerait
    judge = LlmJudge(llm)
    assert (await judge.judge(request("Gracias"))).verdict == "sin_datos"
    assert llm.calls == []
    failing = await judge.judge(request("Ayer fui al cine con mi hermana y vimos una película"))
    assert failing.verdict == "sin_datos" and "indisponible" in failing.reason


class HangingLLM:
    """Client dont l'appel ne revient jamais (comme les appels bloqués vus en eval)."""

    async def chat_json(self, *args, **kwargs):
        await asyncio.Event().wait()


async def test_llm_judge_gives_up_after_its_own_timeout() -> None:
    judge = LlmJudge(HangingLLM(), timeout_sec=0.05)  # type: ignore[arg-type]
    result = await asyncio.wait_for(
        judge.judge(request("Ayer fui al cine con mi hermana y vimos una película")), 2
    )
    assert result.verdict == "sin_datos" and "lent" in result.reason
    assert LlmJudge(FakeLLM([])).timeout_sec == 15


def test_judge_schema_matches_output_model() -> None:
    assert set(JUDGE_SCHEMA["required"]) == set(JudgeOutput.model_fields)
    assert len(JUDGE_SCHEMA["properties"]["nivel_mostrado"]["enum"]) == 12
    with pytest.raises(ValueError):
        JudgeOutput.model_validate(output("B3.1"))


# --- escalier -------------------------------------------------------------------------------


def test_staircase_steps_and_bounds() -> None:
    s = Staircase("A1.2")
    assert s.apply("por_debajo") == "A1.1"
    assert s.apply("por_debajo") == "A1.1"  # plancher
    assert s.apply("sin_datos") == "A1.1"
    assert s.apply("por_encima") == "A1.2"
    top = Staircase("C2.1")
    assert top.apply("por_encima") == "C2.2"
    assert top.apply("por_encima") == "C2.2"  # plafond
    assert top.apply("al_nivel") == "C2.2"
    with pytest.raises(ValueError):
        Staircase("B3.1")


def test_final_level_is_smoothed_over_recent_informative_verdicts() -> None:
    s = Staircase("B1.2")
    assert s.final_level() == "B1.2"  # aucun verdict
    for verdict in ["por_encima", "por_debajo"] * 4:  # oscille B2.1 / B1.2
        s.apply(verdict)
    s.apply("sin_datos")
    assert s.level == "B1.2"
    assert s.final_level() in ("B1.2", "B2.1")
    climbing = Staircase("A2.1")
    for _ in range(4):
        climbing.apply("por_encima")
    for _ in range(6):
        climbing.apply("al_nivel")
    assert climbing.final_level() == "B2.1"


def test_no_smoothing_before_the_first_reversal() -> None:
    # Montée sans retour : la moyenne ramènerait vers le départ ; on garde le niveau courant.
    s = Staircase("A2.1")
    for verdict in ["por_encima", "al_nivel", "por_encima", "por_encima", "por_encima"]:
        s.apply(verdict)
    assert s.first_reversal() is None
    assert s.final_level() == s.level == "B2.1"
    # Premier changement de sens : la montée n'entre plus dans la moyenne.
    s.apply("por_debajo")  # B1.2
    s.apply("por_encima")  # B2.1
    assert s.first_reversal() == 5
    # Moyenne de B1.2 et B2.1 (6,5 arrondi à B2.1). Sans la règle, la fenêtre de 6 aurait
    # repris la montée (A2.2, B1.1, B1.2, B2.1, B1.2, B2.1 : 5,83 → B1.2).
    assert s.final_level() == "B2.1"
    s.apply("sin_datos")
    assert s.final_level() == "B2.1"


# --- prompt ---------------------------------------------------------------------------------


@pytest.mark.parametrize("section", get_args(ExamSectionId))
@pytest.mark.parametrize("exam_type", ["placement", "level_up"])
def test_system_prompt_has_no_placeholder_left(section: ExamSectionId, exam_type: str) -> None:
    prompt = system_prompt(
        name="Léa",
        accent=DEFAULT_ACCENT,
        exam_type=exam_type,  # type: ignore[arg-type]
        section=section,
        remaining_sec=123,
        estimated_level="B1.2" if exam_type == "placement" else "B2",
        target_level="B2" if exam_type == "level_up" else None,
        story_text="Una historia." if section == "comprension" else None,
        previous_section="charla" if section != "charla" else None,
    )
    assert "{{" not in prompt and "}}" not in prompt
    assert f"SECCIÓN ACTUAL: {section} — tiempo restante: 123 segundos." in prompt
    assert ("EXAMEN DE PASO AL NIVEL B2" in prompt) == (exam_type == "level_up")
    assert ("CAMBIO DE SECCIÓN" in prompt) == (section != "charla")


def test_level_up_prompt_requires_target() -> None:
    with pytest.raises(ValueError):
        system_prompt(name="x", accent="y", exam_type="level_up", section="charla",
                      remaining_sec=1, estimated_level="B2")  # fmt: skip


def test_fixed_phrases_and_stage_directions() -> None:
    for key in ("anuncio_historia", "pregunta_1", "pregunta_2", "pregunta_3", "repetir_pregunta",
                "cierre_seccion", "fallo_tecnico"):  # fmt: skip
        assert phrase(key) and "{{" not in phrase(key)
    assert "Léa" in phrase("cierre_examen", nombre="Léa")
    assert len(phrase_variants("acuse")) >= 2
    assert stage_direction("start").startswith("(") and stage_direction("silence").startswith("(")


def test_judge_prompt_has_no_placeholder_left() -> None:
    prompt = judge_prompt(
        section="rol",
        question="¿Qué desea?",
        answer="Un café, por favor {{nombre}}",
        indicators=json.dumps({}),
    )
    # Les valeurs insérées ne sont pas réinterprétées : seul le texte de l'élève contient {{.
    assert prompt.count("{{") == 1
    assert '"nivel_mostrado"' in prompt
    assert len(SECTION_ORDER) == 5
