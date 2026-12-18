"""Tests du service correcteur avec FakeLLM et faux LanguageTool (aucun appel réseau)."""

import itertools
import json
import logging

import httpx
import pytest

from app.config import Settings
from app.corrector.languagetool import (
    FakeLanguageTool,
    LanguageToolClient,
    LanguageToolError,
    LTMatch,
)
from app.corrector.service import CallErrorTracker, CorrectorService, RejectReason
from app.llm.ollama import FakeLLM
from app.shared.types import ErrorCategory

SENTENCE = (
    "Ayer yo soy muy cansado porque trabajé hasta las diez, y mi jefe quiere que vuelvo mañana."
)


def err(original: str, correction: str, category: str = "otro", **extra) -> dict:
    return {
        "original": original,
        "correction": correction,
        "explanationFr": "Explication.",
        "category": category,
        "severity": extra.get("severity", 2),
        "beyondLevel": extra.get("beyondLevel", False),
    }


def output(*errors: dict, good: list[str] | None = None) -> dict:
    return {"errors": list(errors), "goodPoints": good or []}


def make_service(llm: FakeLLM, lt=None, model: str = "gemma3:12b") -> CorrectorService:
    counter = itertools.count(1)
    return CorrectorService(
        llm,
        lt,
        settings=Settings(model_corrector=model),
        id_factory=lambda: f"e{next(counter)}",
    )


async def test_returns_error_items_with_id_and_turn_index() -> None:
    llm = FakeLLM(
        [
            output(
                err("yo soy muy cansado", "estaba muy cansado", "ser_estar"),
                err("quiere que vuelvo", "quiere que vuelva", "subjuntivo", beyondLevel=True),
                good=["« trabajé » bien utilisé."],
            )
        ]
    )
    service = make_service(llm, FakeLanguageTool())
    result = await service.analyze(SENTENCE, level="B1.1", turn_index=4, context="Profe: ¿Y ayer?")

    assert [e.id for e in result.errors] == ["e1", "e2"]
    assert all(e.turn_index == 4 for e in result.errors)
    assert result.errors[0].category is ErrorCategory.SER_ESTAR
    assert result.errors[0].explanation_fr == "Explication."
    assert result.errors[0].model_dump()["turnIndex"] == 4  # clé du contrat d'API
    assert result.beyond_level_ids == {"e2"}
    assert result.good_points == ["« trabajé » bien utilisé."]
    assert result.languagetool_available
    assert not result.llm_failed


async def test_prompt_is_rendered_and_sent_with_schema() -> None:
    sentence = "La gente son muy amables."
    lt = FakeLanguageTool(
        {
            sentence: [
                LTMatch(0, 2, "Mayúscula", "UPPER", "CASING", "typographical", ("La",)),
                LTMatch(
                    17, 7, "Concordancia", "C", "AGREEMENT_VERBS", "inconsistency", ("amable",)
                ),
            ]
        }
    )
    llm = FakeLLM([output()])
    service = make_service(llm, lt)
    await service.analyze(sentence, level="A2.2", turn_index=0, context="")

    call = llm.calls[0]
    assert call["method"] == "chat_json"
    assert call["model"] == "gemma3:12b"
    assert call["options"] == {"temperature": 0}
    system = call["messages"][0]["content"]
    assert call["messages"][0]["role"] == "system"
    assert "Nivel del alumno: A2.2" in system
    assert "«La gente son muy amables.»" in system
    assert "- «amables»: Concordancia Sugerencia: «amable»" in system
    assert "Mayúscula" not in system  # filtré : majuscules
    assert "(sin contexto)" in system
    assert "{{" not in system
    assert "/no_think" not in call["messages"][1]["content"]


async def test_schema_comes_from_prompt_file() -> None:
    service = make_service(FakeLLM())
    assert service.schema["required"] == ["errors", "goodPoints"]


async def test_qwen3_disables_thinking() -> None:
    llm = FakeLLM([output()])
    service = make_service(llm, FakeLanguageTool(), model="qwen3:14b")
    await service.analyze("Hola, ¿qué tal?", level="A2.1", turn_index=0)
    assert llm.calls[0]["messages"][1]["content"].endswith("/no_think")


async def test_invented_original_is_rejected() -> None:
    llm = FakeLLM([output(err("yo estoy cansada", "estaba cansada", "ser_estar"))])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert result.errors == []
    assert [r.reason for r in result.rejected] == [RejectReason.NOT_IN_SENTENCE]


async def test_original_matches_despite_case_accents_and_punctuation() -> None:
    sentence = "la reunion esta en la sala tres."
    llm = FakeLLM([output(err("La reunión está en", "La reunión es en", "ser_estar"))])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        sentence, level="B1.1", turn_index=0
    )
    assert len(result.errors) == 1
    # `original` est repris tel qu'il est dans la phrase transcrite.
    assert result.errors[0].original == "la reunion esta en"


async def test_correction_identical_to_original_is_rejected() -> None:
    llm = FakeLLM([output(err("trabajé hasta", "trabaje hasta", "conjugacion"))])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert result.errors == []
    assert result.rejected[0].reason is RejectReason.NO_CHANGE


async def test_duplicate_in_same_answer_is_dropped() -> None:
    llm = FakeLLM(
        [
            output(
                err("yo soy muy cansado", "estaba muy cansado", "ser_estar"),
                err("Yo soy muy cansado", "estoy muy cansado", "ser_estar"),
            )
        ]
    )
    result = await make_service(llm, FakeLanguageTool()).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert len(result.errors) == 1
    assert result.rejected[0].reason is RejectReason.DUPLICATE_IN_TURN


async def test_duplicates_across_the_call_are_counted_not_resent() -> None:
    answer = output(err("yo soy muy cansado", "estaba muy cansado", "ser_estar"))
    llm = FakeLLM([answer, answer])
    service = make_service(llm, FakeLanguageTool())
    tracker = CallErrorTracker()

    first = await service.analyze(SENTENCE, level="B1.1", turn_index=1, tracker=tracker)
    second = await service.analyze(SENTENCE, level="B1.1", turn_index=3, tracker=tracker)

    assert len(first.errors) == 1 and first.duplicates == []
    assert second.errors == []
    assert [d.turn_index for d in second.duplicates] == [3]
    assert tracker.count("YO SOY MUY CANSADO", "ser_estar") == 2


async def test_same_fragment_other_category_is_not_a_duplicate() -> None:
    llm = FakeLLM(
        [output(err("soy muy cansado", "estaba muy cansado", "ser_estar"))],
    )
    llm.add(output(err("soy muy cansado", "estaba muy cansado", "preterito_imperfecto")))
    service = make_service(llm, FakeLanguageTool())
    tracker = CallErrorTracker()
    await service.analyze(SENTENCE, level="B1.1", turn_index=0, tracker=tracker)
    second = await service.analyze(SENTENCE, level="B1.1", turn_index=1, tracker=tracker)
    assert len(second.errors) == 1


async def test_correction_flagged_by_languagetool_is_doubtful() -> None:
    corrected = SENTENCE.replace("quiere que vuelvo", "quiere que vuelvas")

    def rules(text: str) -> list[LTMatch]:
        if text == corrected:
            start = text.index("vuelvas")
            return [LTMatch(start, 7, "Concordancia", "X", "AGREEMENT_VERBS", "grammar", ())]
        return []

    llm = FakeLLM(
        [
            output(
                err("yo soy muy cansado", "estaba muy cansado", "ser_estar"),
                err("quiere que vuelvo", "quiere que vuelvas", "subjuntivo"),
            )
        ]
    )
    lt = FakeLanguageTool(rules)
    result = await make_service(llm, lt).analyze(SENTENCE, level="B1.1", turn_index=0)

    assert [e.original for e in result.errors] == ["yo soy muy cansado"]
    assert [e.original for e in result.doubtful] == ["quiere que vuelvo"]
    # 1 appel sur la phrase + 1 par correction revérifiée
    assert lt.calls[0] == SENTENCE
    assert corrected in lt.calls
    assert len(lt.calls) == 3


async def test_languagetool_remark_elsewhere_does_not_make_correction_doubtful() -> None:
    def rules(text: str) -> list[LTMatch]:
        # une remarque de grammaire au début de la phrase, loin de la correction
        return [LTMatch(0, 4, "Algo", "X", "GRAMMAR", "grammar", ("Hoy",))]

    llm = FakeLLM([output(err("quiere que vuelvo", "quiere que vuelva", "subjuntivo"))])
    result = await make_service(llm, FakeLanguageTool(rules)).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert len(result.errors) == 1 and result.doubtful == []


async def test_spelling_remark_on_correction_is_ignored() -> None:
    def rules(text: str) -> list[LTMatch]:
        if "vuelva" in text:
            start = text.index("vuelva")
            return [LTMatch(start, 6, "Ortografía", "M", "TYPOS", "misspelling", ("vuélva",))]
        return []

    llm = FakeLLM([output(err("quiere que vuelvo", "quiere que vuelva", "subjuntivo"))])
    result = await make_service(llm, FakeLanguageTool(rules)).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert len(result.errors) == 1


async def test_variante_espana_is_always_severity_one() -> None:
    sentence = "Ayer cogí el autobús para ir al centro."
    llm = FakeLLM([output(err("cogí", "tomé", "variante_espana", severity=3))])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        sentence, level="A2.2", turn_index=0
    )
    assert result.errors[0].severity == 1
    assert result.errors[0].category is ErrorCategory.VARIANTE_ESPANA


async def test_spain_form_labelled_as_error_is_reclassified() -> None:
    sentence = "¿Vosotros vais a venir a la fiesta?"
    llm = FakeLLM([output(err("Vosotros vais", "Ustedes van", "uso_frances", severity=2))])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        sentence, level="A2.2", turn_index=0
    )
    assert result.errors[0].category is ErrorCategory.VARIANTE_ESPANA
    assert result.errors[0].severity == 1


async def test_works_without_languagetool(caplog: pytest.LogCaptureFixture) -> None:
    llm = FakeLLM([output(err("quiere que vuelvo", "quiere que vuelva", "subjuntivo"))])
    with caplog.at_level(logging.WARNING):
        service = make_service(llm, None)
        result = await service.analyze(SENTENCE, level="B1.1", turn_index=0)
    assert len(result.errors) == 1
    assert not result.languagetool_available
    assert "mode dégradé" in caplog.text
    assert "(LanguageTool no disponible)" in llm.calls[0]["messages"][0]["content"]


async def test_languagetool_down_degrades_and_warns_once(caplog: pytest.LogCaptureFixture) -> None:
    llm = FakeLLM(
        [
            output(err("quiere que vuelvo", "quiere que vuelva", "subjuntivo")),
            output(),
        ]
    )
    lt = FakeLanguageTool(fail=True)
    service = make_service(llm, lt)
    with caplog.at_level(logging.WARNING):
        first = await service.analyze(SENTENCE, level="B1.1", turn_index=0)
        await service.analyze("Hola.", level="B1.1", turn_index=1)
    assert len(first.errors) == 1 and first.doubtful == []
    assert not first.languagetool_available
    assert caplog.text.count("mode dégradé") == 1


async def test_languagetool_down_is_not_called_again_to_recheck() -> None:
    llm = FakeLLM(
        [
            output(
                err("yo soy muy cansado", "estaba muy cansado", "ser_estar"),
                err("quiere que vuelvo", "quiere que vuelva", "subjuntivo"),
            )
        ]
    )
    lt = FakeLanguageTool(fail=True)
    result = await make_service(llm, lt).analyze(SENTENCE, level="B1.1", turn_index=0)
    assert len(result.errors) == 2
    assert lt.calls == [SENTENCE]  # un seul appel, pas de revérification


async def test_languagetool_failing_during_recheck_stops_rechecking() -> None:
    calls: list[str] = []

    def rules(text: str) -> list[LTMatch]:
        calls.append(text)
        if len(calls) > 1:
            raise LanguageToolError("lent")
        return []

    class FlakyLT(FakeLanguageTool):
        async def check(self, text: str) -> list[LTMatch]:
            return list(rules(text))

    llm = FakeLLM(
        [
            output(
                err("yo soy muy cansado", "estaba muy cansado", "ser_estar"),
                err("quiere que vuelvo", "quiere que vuelva", "subjuntivo"),
            )
        ]
    )
    result = await make_service(llm, FlakyLT()).analyze(SENTENCE, level="B1.1", turn_index=0)
    assert len(result.errors) == 2 and result.doubtful == []
    assert len(calls) == 2  # phrase + 1re revérification (échouée), pas de 2e


async def test_llm_failure_returns_empty_result() -> None:
    llm = FakeLLM(['{"errors": "pas une liste"}'])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        SENTENCE, level="B1.1", turn_index=0
    )
    assert result.llm_failed
    assert result.errors == [] and result.good_points == []


@pytest.mark.parametrize("sentence", ["", "   ", "\n\t "])
async def test_empty_sentence_returns_empty_result_without_calls(sentence: str) -> None:
    llm = FakeLLM()
    lt = FakeLanguageTool()
    result = await make_service(llm, lt).analyze(sentence, level="A2.1", turn_index=0)
    assert result.errors == [] and not result.llm_failed
    assert llm.calls == [] and lt.calls == []


async def test_no_errors() -> None:
    llm = FakeLLM([output(good=["Bon usage de « ojalá + subjonctif »."])])
    result = await make_service(llm, FakeLanguageTool()).analyze(
        "Ojalá que mañana haga buen tiempo.", level="B1.2", turn_index=2
    )
    assert result.errors == [] and result.all_errors == []
    assert result.good_points == ["Bon usage de « ojalá + subjonctif »."]


# ---------------------------------------------------------------------------
# Client LanguageTool (faux transport httpx)
# ---------------------------------------------------------------------------

LT_RESPONSE = {
    "matches": [
        {
            "message": "Posible error de concordancia.",
            "offset": 17,
            "length": 7,
            "replacements": [{"value": "amable"}, {"value": "a"}, {"value": "b"}, {"value": "c"}],
            "rule": {
                "id": "CONCORDANCIAS_ATRIBUTO",
                "issueType": "inconsistency",
                "category": {"id": "AGREEMENT_VERBS", "name": "Concordancia"},
            },
        }
    ]
}


async def test_languagetool_client_parses_matches() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = request.content.decode()
        return httpx.Response(200, json=LT_RESPONSE)

    async with LanguageToolClient(transport=httpx.MockTransport(handler)) as client:
        matches = await client.check("La gente son muy amables.")
    assert seen["path"] == "/v2/check"
    assert "language=es" in seen["body"]
    assert matches == [
        LTMatch(17, 7, "Posible error de concordancia.", "CONCORDANCIAS_ATRIBUTO",
                "AGREEMENT_VERBS", "inconsistency", ("amable", "a", "b"))
    ]
    assert matches[0].fragment("La gente son muy amables.") == "amables"


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500, text="boom"), httpx.Response(200, text="pas du json")],
)
async def test_languagetool_client_errors(response: httpx.Response) -> None:
    transport = httpx.MockTransport(lambda request: response)
    async with LanguageToolClient(transport=transport) as client:
        with pytest.raises(LanguageToolError):
            await client.check("Hola")


async def test_languagetool_client_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.extensions["timeout"]["read"] == 2.0  # délai par défaut
        raise httpx.ReadTimeout("trop lent", request=request)

    async with LanguageToolClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LanguageToolError):
            await client.check("Hola")


async def test_languagetool_client_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    async with LanguageToolClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LanguageToolError):
            await client.check("Hola")


def test_lt_match_overlaps() -> None:
    match = LTMatch(5, 3, "m", "r", "GRAMMAR")
    assert match.overlaps(7, 10)
    assert match.overlaps(0, 6)
    assert not match.overlaps(8, 12)
    assert not match.overlaps(0, 5)


def test_fake_languagetool_dict_rules() -> None:
    match = LTMatch(0, 1, "m", "r", "GRAMMAR")
    fake = FakeLanguageTool({"a": [match]})
    import asyncio

    assert asyncio.run(fake.check("a")) == [match]
    assert asyncio.run(fake.check("b")) == []
    assert json.dumps(fake.calls) == '["a", "b"]'
