"""Tests du FakeLLM et du client Ollama (avec un faux transport httpx : aucun appel réseau)."""

import json

import httpx
import pytest

from app.llm.ollama import FakeLLM, LLMClient, LLMError, OllamaClient
from app.shared.types import CorrectorOutput, ErrorCategory

MESSAGES = [
    {"role": "system", "content": "Eres Profe."},
    {"role": "user", "content": "Hola"},
]

CORRECTOR_JSON = {
    "errors": [
        {
            "original": "quiere que vuelvo",
            "correction": "quiere que vuelva",
            "explanationFr": "Après « querer que », subjonctif.",
            "category": "subjuntivo",
            "severity": 2,
            "beyondLevel": False,
        }
    ],
    "goodPoints": [],
}


# --- FakeLLM -------------------------------------------------------------------------------


async def test_fake_llm_scripted_responses_in_order() -> None:
    llm = FakeLLM(["¡Hola! ¿Qué tal?", "Muy bien."])
    assert await llm.chat(MESSAGES) == "¡Hola! ¿Qué tal?"
    assert await llm.chat(MESSAGES, model="m") == "Muy bien."
    assert llm.remaining == 0
    assert [c["method"] for c in llm.calls] == ["chat", "chat"]
    assert llm.calls[1]["model"] == "m"
    assert llm.calls[0]["messages"] == MESSAGES
    with pytest.raises(LLMError):
        await llm.chat(MESSAGES)


async def test_fake_llm_stream_rebuilds_text() -> None:
    llm = FakeLLM(["Hola, ¿cómo estás hoy?"])
    chunks = [c async for c in llm.chat_stream(MESSAGES)]
    assert len(chunks) > 1
    assert "".join(chunks) == "Hola, ¿cómo estás hoy?"


async def test_fake_llm_chat_json_validates() -> None:
    llm = FakeLLM([CORRECTOR_JSON, json.dumps(CORRECTOR_JSON), {"errors": "pas une liste"}])
    out = await llm.chat_json(MESSAGES, CorrectorOutput)
    assert out.errors[0].category is ErrorCategory.SUBJUNTIVO
    assert (await llm.chat_json(MESSAGES, CorrectorOutput)) == out
    with pytest.raises(LLMError, match="CorrectorOutput"):
        await llm.chat_json(MESSAGES, CorrectorOutput)


def test_clients_follow_the_protocol() -> None:
    def use(client: LLMClient) -> LLMClient:
        return client

    assert use(FakeLLM()) is not None
    assert use(OllamaClient(default_model="m")) is not None


# --- OllamaClient avec httpx.MockTransport ---------------------------------------------------


def mock_client(handler, **kwargs) -> OllamaClient:
    return OllamaClient(
        "http://ollama.test",
        default_model="tutor-model",
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


async def test_ollama_chat_non_streamed() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "¡Hola!"}})

    async with mock_client(handler) as client:
        assert await client.chat(MESSAGES, options={"temperature": 0.7}) == "¡Hola!"
    assert seen["path"] == "/api/chat"
    assert seen["body"]["model"] == "tutor-model"
    assert seen["body"]["stream"] is False
    assert seen["body"]["options"] == {"temperature": 0.7}
    assert "format" not in seen["body"]


async def test_ollama_chat_stream() -> None:
    lines = [
        {"message": {"content": "Hola, "}, "done": False},
        {"message": {"content": "¿qué tal?"}, "done": False},
        {"message": {"content": ""}, "done": True},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["stream"] is True
        body = "\n".join(json.dumps(line) for line in lines) + "\n"
        return httpx.Response(200, content=body.encode())

    async with mock_client(handler) as client:
        chunks = [c async for c in client.chat_stream(MESSAGES, model="other")]
    assert chunks == ["Hola, ", "¿qué tal?"]


async def test_ollama_chat_json_sends_schema_and_validates() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": json.dumps(CORRECTOR_JSON)}})

    async with mock_client(handler) as client:
        out = await client.chat_json(MESSAGES, CorrectorOutput, options={"temperature": 0})
        assert out.errors[0].correction == "quiere que vuelva"
        assert seen["body"]["format"] == CorrectorOutput.model_json_schema()

        custom = {"type": "object"}
        await client.chat_json(MESSAGES, CorrectorOutput, schema=custom)
        assert seen["body"]["format"] == custom


async def test_ollama_errors_are_wrapped() -> None:
    async with mock_client(lambda r: httpx.Response(404, json={"error": "model not found"})) as c:
        with pytest.raises(LLMError):
            await c.chat(MESSAGES)
    async with mock_client(lambda r: httpx.Response(200, json={"message": {"content": "{"}})) as c:
        with pytest.raises(LLMError):
            await c.chat_json(MESSAGES, CorrectorOutput)
    async with OllamaClient("http://ollama.test") as c:
        with pytest.raises(LLMError, match="modèle"):
            await c.chat(MESSAGES)


async def test_ollama_http_error_includes_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model 'tutor-model' not found"})

    async with mock_client(handler) as c:
        with pytest.raises(LLMError, match="model 'tutor-model' not found") as exc:
            await c.chat(MESSAGES)
        assert "404" in str(exc.value)
        with pytest.raises(LLMError, match="not found"):
            await c.chat_json(MESSAGES, CorrectorOutput)


async def test_ollama_http_error_with_plain_text_body_is_truncated() -> None:
    body = "x" * 5000
    async with mock_client(lambda r: httpx.Response(500, text=body)) as c:
        with pytest.raises(LLMError) as exc:
            await c.chat(MESSAGES)
    assert "xxx" in str(exc.value)
    assert len(str(exc.value)) < 1000


async def test_ollama_stream_http_error_includes_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        # Corps fourni en flux : il n'est pas lu tant que le client ne fait pas aread().
        return httpx.Response(404, stream=httpx.ByteStream(b'{"error": "model not found"}'))

    async with mock_client(handler) as c:
        with pytest.raises(LLMError, match="model not found"):
            async for _ in c.chat_stream(MESSAGES):
                pass


@pytest.mark.parametrize("raw", [b"[1, 2]", b'"texte"', b"3", b"null"])
async def test_ollama_non_object_json_raises_llm_error(raw: bytes) -> None:
    async with mock_client(lambda r: httpx.Response(200, content=raw)) as c:
        with pytest.raises(LLMError, match="objet JSON"):
            await c.chat(MESSAGES)
        with pytest.raises(LLMError, match="objet JSON"):
            await c.chat_json(MESSAGES, CorrectorOutput)


async def test_ollama_stream_non_object_json_line_raises_llm_error() -> None:
    async with mock_client(lambda r: httpx.Response(200, content=b"[1, 2]\n")) as c:
        with pytest.raises(LLMError, match="objet JSON"):
            async for _ in c.chat_stream(MESSAGES):
                pass


async def test_ollama_think_is_sent_only_when_given() -> None:
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": json.dumps(CORRECTOR_JSON)}})

    async with mock_client(handler) as client:
        await client.chat(MESSAGES)
        await client.chat(MESSAGES, think=False)
        await client.chat_json(MESSAGES, CorrectorOutput, think=False)
        await client.chat_json(MESSAGES, CorrectorOutput, think=True)
    assert "think" not in bodies[0]
    assert bodies[1]["think"] is False
    assert bodies[2]["think"] is False and "format" in bodies[2]
    assert bodies[3]["think"] is True


async def test_fake_llm_records_think() -> None:
    llm = FakeLLM(["Hola", CORRECTOR_JSON])
    await llm.chat(MESSAGES, think=False)
    await llm.chat_json(MESSAGES, CorrectorOutput, think=False)
    assert [c["think"] for c in llm.calls] == [False, False]
