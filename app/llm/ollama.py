"""Client LLM minimal sur l'API HTTP d'Ollama (POST /api/chat), plus un faux client pour les tests.

Trois usages :
- `chat` : réponse complète, non streamée ;
- `chat_stream` : générateur async des morceaux de texte (pour le tuteur, phrase par phrase) ;
- `chat_json` : sortie forcée par un schéma JSON (paramètre `format` d'Ollama), validée par
  un modèle Pydantic (correcteur, évaluateur).
"""

import json
from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any, Literal, Protocol, TypedDict, TypeVar

import httpx
from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


class ChatMessage(TypedDict):
    """Message au format d'Ollama."""

    role: Literal["system", "user", "assistant"]
    content: str


class LLMError(RuntimeError):
    """Erreur lors d'un appel au LLM (réseau, HTTP, réponse invalide)."""


_MAX_ERROR_BODY_CHARS = 500


def _describe_http_error(exc: httpx.HTTPError) -> str:
    """Message d'une erreur httpx, avec le corps de la réponse d'Ollama s'il est disponible.

    Ollama explique ses erreurs dans le corps (ex. {"error": "model 'x' not found"}) : sans lui,
    on n'aurait que « 404 Not Found ». Le corps est ignoré s'il n'a pas été lu (flux).
    """
    message = str(exc)
    response = exc.response if isinstance(exc, httpx.HTTPStatusError) else None
    if response is None:
        return message
    try:
        body = response.text.strip()
    except httpx.ResponseNotRead:
        return message
    try:
        parsed = json.loads(body)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict) and "error" in parsed:
        body = str(parsed["error"])
    if len(body) > _MAX_ERROR_BODY_CHARS:
        body = body[:_MAX_ERROR_BODY_CHARS] + "…"
    return f"{message} — réponse d'Ollama : {body}" if body else message


class LLMClient(Protocol):
    """Interface commune au client Ollama et au FakeLLM."""

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> str:
        """Renvoie la réponse complète du modèle."""
        ...

    def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """Renvoie un générateur async des morceaux de texte, au fil de la génération."""
        ...

    async def chat_json(
        self,
        messages: Sequence[ChatMessage],
        output_model: type[ModelT],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        schema: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> ModelT:
        """Force une sortie JSON et la renvoie validée par `output_model`."""
        ...


def parse_json_output(raw: str | Mapping[str, Any], output_model: type[ModelT]) -> ModelT:
    """Valide une sortie JSON (texte ou dict) avec un modèle Pydantic ; lève LLMError sinon."""
    try:
        if isinstance(raw, str):
            return output_model.model_validate_json(raw)
        return output_model.model_validate(raw)
    except ValueError as exc:  # ValidationError hérite de ValueError
        raise LLMError(f"Sortie JSON invalide pour {output_model.__name__} : {exc}") from exc


class OllamaClient:
    """Client async pour Ollama. `transport` permet d'injecter un faux transport httpx en test."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        default_model: str | None = None,
        *,
        timeout_s: float = 120.0,
        keep_alive: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.default_model = default_model
        self.keep_alive = keep_alive
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=timeout_s, transport=transport
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "OllamaClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    def _payload(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None,
        options: Mapping[str, Any] | None,
        stream: bool,
        format_: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> dict[str, Any]:
        chosen = model or self.default_model
        if not chosen:
            raise LLMError("Aucun modèle indiqué (ni `model`, ni `default_model`).")
        payload: dict[str, Any] = {
            "model": chosen,
            "messages": [dict(m) for m in messages],
            "stream": stream,
        }
        if options:
            payload["options"] = dict(options)
        if format_ is not None:
            payload["format"] = dict(format_)
        if self.keep_alive is not None:
            payload["keep_alive"] = self.keep_alive
        if think is not None:
            # Modèles qui « réfléchissent » (ex. qwen3) : `think: false` coupe la réflexion. À ne
            # pas envoyer aux autres modèles (absent = comportement par défaut d'Ollama).
            payload["think"] = think
        return payload

    async def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise LLMError(f"Appel à Ollama échoué : {_describe_http_error(exc)}") from exc
        except ValueError as exc:
            raise LLMError(f"Réponse d'Ollama illisible : {exc}") from exc
        if not isinstance(data, dict):
            raise LLMError(f"Réponse d'Ollama inattendue (objet JSON attendu) : {data!r:.200}")
        if "error" in data:
            raise LLMError(f"Ollama a renvoyé une erreur : {data['error']}")
        return data

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> str:
        data = await self._post_chat(
            self._payload(messages, model=model, options=options, stream=False, think=think)
        )
        return data.get("message", {}).get("content", "")

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        payload = self._payload(messages, model=model, options=options, stream=True)
        try:
            async with self._client.stream("POST", "/api/chat", json=payload) as response:
                if response.is_error:
                    await response.aread()  # sans lecture, le corps de l'erreur serait perdu
                response.raise_for_status()
                # Ollama renvoie du NDJSON : un objet JSON par ligne.
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if not isinstance(chunk, dict):
                        raise LLMError(
                            f"Flux d'Ollama inattendu (objet JSON attendu) : {chunk!r:.200}"
                        )
                    if "error" in chunk:
                        raise LLMError(f"Ollama a renvoyé une erreur : {chunk['error']}")
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        yield content
                    if chunk.get("done"):
                        break
        except httpx.HTTPError as exc:
            raise LLMError(f"Appel à Ollama échoué : {_describe_http_error(exc)}") from exc
        except ValueError as exc:
            raise LLMError(f"Flux d'Ollama illisible : {exc}") from exc

    async def chat_json(
        self,
        messages: Sequence[ChatMessage],
        output_model: type[ModelT],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        schema: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> ModelT:
        """Sortie structurée. Par défaut, le schéma envoyé est celui du modèle Pydantic ;
        `schema` permet d'envoyer à la place un schéma écrit à la main (ex. celui d'un prompt)."""
        format_ = schema if schema is not None else output_model.model_json_schema()
        data = await self._post_chat(
            self._payload(
                messages, model=model, options=options, stream=False, format_=format_, think=think
            )
        )
        return parse_json_output(data.get("message", {}).get("content", ""), output_model)


class FakeLLM:
    """Faux LLM pour les tests : renvoie, dans l'ordre, les réponses scénarisées.

    Chaque réponse est un texte, ou un dict (sérialisé en JSON) pour `chat_json`.
    Les appels reçus sont gardés dans `calls` pour vérifier les messages envoyés.
    """

    def __init__(self, responses: Sequence[str | Mapping[str, Any]] = ()) -> None:
        self._responses: list[str | Mapping[str, Any]] = list(responses)
        self.calls: list[dict[str, Any]] = []

    def add(self, *responses: str | Mapping[str, Any]) -> None:
        """Ajoute des réponses à la fin du scénario."""
        self._responses.extend(responses)

    @property
    def remaining(self) -> int:
        return len(self._responses)

    def _next(self, method: str, messages: Sequence[ChatMessage], **kwargs: Any) -> Any:
        self.calls.append({"method": method, "messages": list(messages), **kwargs})
        if not self._responses:
            raise LLMError("FakeLLM : plus aucune réponse scénarisée.")
        return self._responses.pop(0)

    @staticmethod
    def _as_text(response: str | Mapping[str, Any]) -> str:
        return response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> str:
        return self._as_text(
            self._next("chat", messages, model=model, options=options, think=think)
        )

    async def chat_stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        text = self._as_text(self._next("chat_stream", messages, model=model, options=options))
        # Découpe en mots (espaces conservés) pour imiter un flux.
        for piece in text.split(" ")[:-1]:
            yield piece + " "
        last = text.split(" ")[-1]
        if last:
            yield last

    async def chat_json(
        self,
        messages: Sequence[ChatMessage],
        output_model: type[ModelT],
        *,
        model: str | None = None,
        options: Mapping[str, Any] | None = None,
        schema: Mapping[str, Any] | None = None,
        think: bool | None = None,
    ) -> ModelT:
        response = self._next(
            "chat_json",
            messages,
            model=model,
            options=options,
            output_model=output_model,
            think=think,
        )
        return parse_json_output(response, output_model)
