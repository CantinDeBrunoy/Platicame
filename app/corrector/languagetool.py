"""Client minimal du serveur HTTP de LanguageTool (POST /v2/check), plus un faux pour les tests.

LanguageTool tourne en natif avec Java (voir scripts/languagetool.ps1), par défaut sur
http://localhost:8010 (`Settings.languagetool_url`).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

import httpx


class LanguageToolError(RuntimeError):
    """LanguageTool injoignable ou réponse illisible."""


@dataclass(frozen=True)
class LTMatch:
    """Une remarque de LanguageTool sur un texte."""

    offset: int
    length: int
    message: str
    rule_id: str
    category_id: str
    issue_type: str = ""
    replacements: tuple[str, ...] = ()

    def fragment(self, text: str) -> str:
        """Renvoie le passage du texte visé par la remarque."""
        return text[self.offset : self.offset + self.length]

    def overlaps(self, start: int, end: int) -> bool:
        """Vrai si la remarque touche l'intervalle [start, end[ du texte."""
        return self.offset < end and start < self.offset + self.length


class GrammarChecker(Protocol):
    """Interface commune au client LanguageTool et au faux client des tests."""

    async def check(self, text: str) -> list[LTMatch]:
        """Renvoie toutes les remarques (non filtrées) de LanguageTool sur `text`."""
        ...


def parse_matches(data: dict) -> list[LTMatch]:
    """Convertit la réponse JSON de /v2/check en LTMatch."""
    matches = []
    for raw in data.get("matches", []):
        rule = raw.get("rule", {})
        matches.append(
            LTMatch(
                offset=int(raw["offset"]),
                length=int(raw["length"]),
                message=raw.get("message", ""),
                rule_id=rule.get("id", ""),
                category_id=rule.get("category", {}).get("id", ""),
                issue_type=rule.get("issueType", ""),
                replacements=tuple(r.get("value", "") for r in raw.get("replacements", [])[:3]),
            )
        )
    return matches


class LanguageToolClient:
    """Client async de LanguageTool. `transport` permet d'injecter un faux transport httpx."""

    def __init__(
        self,
        base_url: str = "http://localhost:8010",
        *,
        language: str = "es",
        # Court : la revérification ne doit pas retarder les cartes. Au-delà, mode dégradé.
        timeout_s: float = 2.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.language = language
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=timeout_s, transport=transport
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "LanguageToolClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def check(self, text: str) -> list[LTMatch]:
        try:
            response = await self._client.post(
                "/v2/check", data={"text": text, "language": self.language}
            )
            response.raise_for_status()
            return parse_matches(response.json())
        except httpx.HTTPError as exc:
            raise LanguageToolError(f"Appel à LanguageTool échoué : {exc}") from exc
        except (ValueError, KeyError) as exc:
            raise LanguageToolError(f"Réponse de LanguageTool illisible : {exc}") from exc


@dataclass
class FakeLanguageTool:
    """Faux LanguageTool pour les tests.

    `rules` : fonction (texte → remarques), ou dict {texte exact : remarques}.
    `fail` : si vrai, chaque appel lève LanguageToolError (pour tester le mode dégradé).
    Les textes reçus sont gardés dans `calls`.
    """

    rules: Callable[[str], Sequence[LTMatch]] | dict[str, Sequence[LTMatch]] = field(
        default_factory=dict
    )
    fail: bool = False
    calls: list[str] = field(default_factory=list)

    async def check(self, text: str) -> list[LTMatch]:
        self.calls.append(text)
        if self.fail:
            raise LanguageToolError("FakeLanguageTool : indisponible.")
        if callable(self.rules):
            return list(self.rules(text))
        return list(self.rules.get(text, ()))
