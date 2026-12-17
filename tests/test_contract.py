"""Vérifie que app/shared/types.py couvre le contrat TypeScript de prompts/01_gpt_interface.md.

Le TypeScript est lu directement dans le fichier de prompt : si le contrat change, ce test
casse et signale qu'il faut mettre à jour les types (via le manager).
"""

import re
import typing

import pytest
from pydantic import BaseModel

from app.prompts import PROMPTS_DIR, load_block
from app.shared import types as t

CONTRACT_HEADING = "Contrat d'API (le backend respectera exactement ces formes)"


def contract_blocks() -> str:
    """Renvoie le texte des deux blocs TypeScript du contrat (types partagés + LiveEvent)."""
    text = (PROMPTS_DIR / "01_gpt_interface.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```ts\n(.*?)```", text.replace("\r\n", "\n"), flags=re.DOTALL)
    assert len(blocks) == 2
    assert load_block("01_gpt_interface.md", CONTRACT_HEADING) == blocks[0].rstrip("\n")
    return "\n".join(re.sub(r"//[^\n]*", "", b) for b in blocks)


def matching_brace(text: str, start: int) -> int:
    """Index de l'accolade fermante qui correspond à l'accolade ouvrante en `start`."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    raise AssertionError("accolade non fermée")


def parse_fields(body: str) -> dict[str, tuple[bool, str]]:
    """Champs de premier niveau d'un objet TS : nom → (optionnel, texte du type)."""
    fields: dict[str, tuple[bool, str]] = {}
    i = 0
    pattern = re.compile(r"\s*(\w+)(\?)?\s*:\s*")
    while i < len(body):
        m = pattern.match(body, i)
        if not m:
            i += 1
            continue
        j = m.end()
        start = j
        depth = 0
        while j < len(body) and not (depth == 0 and body[j] == ";"):
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
            j += 1
        fields[m.group(1)] = (bool(m.group(2)), body[start:j].strip())
        i = j + 1
    return fields


def interfaces(ts: str) -> dict[str, tuple[str | None, str]]:
    """Interfaces TS : nom → (interface parente, corps)."""
    result = {}
    for m in re.finditer(r"interface (\w+)(?: extends (\w+))?\s*\{", ts):
        end = matching_brace(ts, m.end() - 1)
        result[m.group(1)] = (m.group(2), ts[m.end() : end])
    return result


def nested_model(annotation: object) -> type[BaseModel] | None:
    """Trouve le modèle Pydantic dans une annotation (list[X], X | None…)."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for arg in typing.get_args(annotation):
        found = nested_model(arg)
        if found:
            return found
    return None


def assert_same_fields(model: type[BaseModel], ts_fields: dict[str, tuple[bool, str]]) -> None:
    by_alias = {(f.alias or name): f for name, f in model.model_fields.items()}
    assert set(by_alias) == set(ts_fields), model.__name__
    for name, (optional, ts_type) in ts_fields.items():
        field = by_alias[name]
        # Le discriminant `type` des événements a une valeur par défaut : il est toujours émis.
        if name != "type":
            assert field.is_required() is not optional, f"{model.__name__}.{name}"
        if ts_type.startswith("{"):
            sub = nested_model(field.annotation)
            assert sub is not None, f"{model.__name__}.{name} devrait être un modèle"
            assert_same_fields(sub, parse_fields(ts_type[1 : matching_brace(ts_type, 0)]))


def collect_fields(ifaces: dict, name: str) -> dict[str, tuple[bool, str]]:
    parent, body = ifaces[name]
    fields = collect_fields(ifaces, parent) if parent else {}
    fields.update(parse_fields(body))
    return fields


def literal_values(ts: str, alias: str) -> list[str]:
    m = re.search(rf"type {alias} = ([^;]+);", ts)
    assert m is not None
    return re.findall(r'"(\w+)"', m.group(1))


def test_contract_declares_expected_interfaces() -> None:
    assert set(interfaces(contract_blocks())) == {
        "SkillScore",
        "Profile",
        "ErrorItem",
        "VocabItem",
        "SessionReport",
        "ExamReport",
    }


@pytest.mark.parametrize(
    "name", ["SkillScore", "Profile", "ErrorItem", "VocabItem", "SessionReport", "ExamReport"]
)
def test_interface_fields_match(name: str) -> None:
    ifaces = interfaces(contract_blocks())
    assert_same_fields(getattr(t, name), collect_fields(ifaces, name))


def test_exam_report_extends_session_report() -> None:
    assert issubclass(t.ExamReport, t.SessionReport)


@pytest.mark.parametrize(("alias", "py_type"), [("CefrLevel", t.CefrLevel), ("SkillId", t.SkillId)])
def test_literal_aliases_match(alias: str, py_type: object) -> None:
    assert literal_values(contract_blocks(), alias) == list(typing.get_args(py_type))


def test_live_event_variants_match() -> None:
    ts = contract_blocks()
    start = ts.index("type LiveEvent")
    variants = {}
    for m in re.finditer(r"\{", ts[start:]):
        pos = start + m.start()
        if pos <= max(variants.values(), default=-1):
            continue
        end = matching_brace(ts, pos)
        fields = parse_fields(ts[pos + 1 : end])
        variant = re.search(r'"(\w+)"', fields["type"][1])
        assert variant is not None
        variants[variant.group(1)] = end
        model = next(
            cls
            for cls in typing.get_args(typing.get_args(t.LiveEvent)[0])
            if cls.model_fields["type"].default == variant.group(1)
        )
        assert_same_fields(model, fields)
    assert set(variants) == {
        "state",
        "transcript",
        "correction",
        "exam_section",
        "latency",
        "call_ended",
    }


def test_client_events_match() -> None:
    text = (PROMPTS_DIR / "01_gpt_interface.md").read_text(encoding="utf-8")
    line = next(li for li in text.splitlines() if li.startswith("Événements envoyés par"))
    found = re.findall(r'type: "(\w+)"', line)
    models = typing.get_args(typing.get_args(t.ClientEvent)[0])
    assert found == [cls.model_fields["type"].default for cls in models]
