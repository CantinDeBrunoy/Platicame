"""Tests de la validation des données du programme, et des vraies données."""

import pytest
from pydantic import ValidationError

from app.curriculum.models import Curriculum, SubLevelFile
from app.curriculum.validation import (
    SUB_LEVELS,
    character_origin,
    load_curriculum,
    spain_forms,
    validate,
    voseo_forms,
)
from app.db.catalog import SCENARIOS
from tests.curriculum.factories import make_roleplay, make_unit

# ---------------------------------------------------------------------------
# Un programme valide, construit à la main, puis cassé de différentes façons
# ---------------------------------------------------------------------------


def block(units, sub_level="A1.1"):
    return SubLevelFile(sub_level=sub_level, title_fr="Bloc", units=units)


def valid_block():
    return block(
        [
            make_unit("u1", "A1.1", []),
            make_unit("u2", "A1.1", ["u1"]),
            make_unit("u3", "A1.1", ["u1"]),
            make_unit("u4", "A1.1", ["u2"]),
            make_unit("p1", "A1.1", ["u1", "u2", "u3", "u4"], project=True),
        ]
    )


def problems_of(*blocks):
    return validate(Curriculum(sub_levels=list(blocks)))


def test_synthetic_program_is_valid():
    assert problems_of(valid_block()) == []


def test_duplicate_ids_are_reported():
    units = valid_block().units
    units[1] = units[1].model_copy(update={"id": "u1"})
    assert any("en double" in p for p in problems_of(block(units)))


def test_prerequisite_after_the_unit_and_cycles_are_reported():
    units = valid_block().units
    units[0] = units[0].model_copy(update={"prerequisites": ["u2"]})
    problems = problems_of(block(units))
    assert any("placé après" in p for p in problems)
    assert any("cycle de prérequis" in p for p in problems)


def test_unknown_prerequisite_is_reported_unless_partial():
    units = valid_block().units
    units[0] = units[0].model_copy(update={"prerequisites": ["nope"]})
    assert any("prérequis inconnu" in p for p in problems_of(block(units)))
    curriculum = Curriculum(sub_levels=[block(units)])
    assert not any("prérequis inconnu" in p for p in validate(curriculum, partial=True))


def test_less_than_three_roleplays_is_refused():
    unit = make_unit("u1", "A1.1", [])
    with pytest.raises(ValidationError):
        data = unit.model_dump()
        type(unit).model_validate({**data, "roleplays": data["roleplays"][:2]})


def test_sub_level_shape_is_checked():
    units = valid_block().units[:3] + valid_block().units[4:]
    assert any("4 unités puis 1 projet" in p for p in problems_of(block(units)))


def test_spain_forms_are_reported():
    units = valid_block().units
    rp = units[0].roleplays[0].model_copy(
        update={"situation_es": "Vosotros cogéis el coche y tomáis un zumo."}
    )
    units[0] = units[0].model_copy(update={"roleplays": [rp, *units[0].roleplays[1:]]})
    problems = [p for p in problems_of(block(units)) if "forme d'Espagne" in p]
    assert problems
    for word in ("vosotros", "cogeis", "coche", "zumo"):
        assert word in problems[0]


@pytest.mark.parametrize(
    "text",
    [
        "Vale la pena visitar Oaxaca.",
        "Vivo en el tercer piso.",
        "Vivo en París desde hace un año.",
        "El conductor del bus es muy amable.",
        "Ustedes van a tomar un jugo en el carro.",
    ],
)
def test_latin_american_forms_are_accepted(text):
    assert spain_forms(text) == []


@pytest.mark.parametrize(
    "text", ["Vale, nos vemos.", "Mi piso es grande.", "¿Coges el metro?", "Sois muy majos."]
)
def test_spain_only_forms_are_caught(text):
    assert spain_forms(text)


def test_voseo_before_a2_2_is_refused():
    units = valid_block().units
    rp = units[0].roleplays[0]
    character = rp.character.model_copy(update={"voseo": True})
    voseo_rp = rp.model_copy(update={"character": character})
    units[0] = units[0].model_copy(update={"roleplays": [voseo_rp, *units[0].roleplays[1:]]})
    assert any("voseo" in p for p in problems_of(block(units)))


def test_unknown_voice_and_scenario_are_reported():
    units = valid_block().units
    rp = units[0].roleplays[0]
    character = rp.character.model_copy(update={"voice": "es-ES-male-1"})
    broken = rp.model_copy(update={"character": character, "scenario_id": "nope"})
    units[0] = units[0].model_copy(update={"roleplays": [broken, *units[0].roleplays[1:]]})
    problems = problems_of(block(units))
    assert any("voix inconnue" in p for p in problems)
    assert any("scénario inconnu" in p for p in problems)


def test_target_word_must_come_from_the_unit_or_its_prerequisites():
    units = valid_block().units
    ok = make_roleplay("u2-extra", ["u1 palabra 3", "u2 palabra 1", "u2 palabra 2", "u2 palabra 4"])
    bad = make_roleplay("u2-bad", ["u3 palabra 1", "u2 palabra 1", "u2 palabra 2", "u2 palabra 4"])
    units[1] = units[1].model_copy(update={"roleplays": [*units[1].roleplays, ok, bad]})
    problems = problems_of(block(units))
    assert not any("u2-extra" in p for p in problems)
    assert any("u2-bad" in p and "u3 palabra 1" in p for p in problems)


def test_core_word_needs_an_example():
    units = valid_block().units
    vocab = list(units[0].vocabulary)
    vocab[0] = vocab[0].model_copy(update={"example": None})
    units[0] = units[0].model_copy(update={"vocabulary": vocab})
    assert any("n'a pas d'exemple" in p for p in problems_of(block(units)))


# ---------------------------------------------------------------------------
# Les vraies données de data/curriculum/
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def real():
    return load_curriculum()


def test_real_data_is_valid_and_complete(real):
    assert [b.sub_level for b in real.sub_levels] == list(SUB_LEVELS)
    assert len(real.units) == 40
    assert sum(u.kind == "unit" for u in real.units) == 32
    for unit in real.units:
        assert len(unit.roleplays) >= 3
        assert unit.mission.objectives_es


def test_real_data_codes_follow_the_programme(real):
    codes = [u.code for u in real.units if u.kind == "unit"]
    assert codes == [f"U{n:02d}" for n in range(1, 33)]


def test_real_data_reuses_every_catalogue_scenario(real):
    used = {rp.scenario_id for u in real.units for rp in u.roleplays if rp.scenario_id}
    assert used == {s.id for s in SCENARIOS}


def test_real_data_has_no_spain_forms(real):
    # Déjà couvert par validate(), mais explicite : c'est un critère d'acceptation.
    assert not [p for p in validate(real) if "forme d'Espagne" in p]


# ---------------------------------------------------------------------------
# Corrections après relecture
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("position", [0, 3])
def test_roleplay_id_equal_to_a_unit_id_is_reported(position):
    """Que l'unité au même id vienne avant (u1) ou après (u4) le jeu de rôle."""
    units = valid_block().units
    clash = "u4" if position == 0 else "u1"
    rp = units[position].roleplays[0].model_copy(update={"id": clash})
    units[position] = units[position].model_copy(
        update={"roleplays": [rp, *units[position].roleplays[1:]]}
    )
    assert any("égal à un identifiant d'unité" in p for p in problems_of(block(units)))


@pytest.mark.parametrize(
    "text",
    ["¿Vos sos de acá?", "Si tenés tiempo, vení a casa.", "Mirá, ¿querés un café?"],
)
def test_voseo_forms_are_found(text):
    assert voseo_forms(text)


@pytest.mark.parametrize(
    "text",
    [
        "El viernes salí con amigos.",
        "¿Tienes tiempo? Ven a casa.",
        "Después del curso de inglés, Tomás ve a los bebés.",
    ],
)
def test_tu_and_common_words_are_not_voseo(text):
    assert voseo_forms(text) == []


def test_voseo_in_texts_before_a2_2_is_refused():
    units = valid_block().units
    rp = units[0].roleplays[0].model_copy(update={"situation_es": "¿Vos sos de acá?"})
    units[0] = units[0].model_copy(update={"roleplays": [rp, *units[0].roleplays[1:]]})
    assert any("voseo avant" in p for p in problems_of(block(units)))


@pytest.mark.parametrize(
    ("voice", "country", "ok"),
    [
        ("es-MX-male-1", "Mexique", True),
        ("es-MX-male-1", "Chili", False),
        ("es-CO-female-1", "Pérou", False),
        ("es-AR-female-1", "Uruguay", True),
        ("es-LA-neutral-1", "Chili", True),
    ],
)
def test_national_voice_only_for_its_country(voice, country, ok):
    units = valid_block().units
    rp = units[0].roleplays[0]
    # accent sans mot-clé d'origine : le pays de la scène fait foi
    character = rp.character.model_copy(update={"voice": voice, "accent": "neutro"})
    changed = rp.model_copy(update={"character": character, "country": country})
    units[0] = units[0].model_copy(update={"roleplays": [changed, *units[0].roleplays[1:]]})
    reported = any(f"voix {voice}" in p for p in problems_of(block(units)))
    assert reported is not ok


@pytest.mark.parametrize(
    ("accent", "scene", "origin"),
    [
        ("venezolano (Barquisimeto), con algunas palabras mexicanas", "Mexique", "Venezuela"),
        ("caraqueño (Venezuela), vive en Bogotá desde hace seis años", "Colombie", "Venezuela"),
        ("chilango (Ciudad de México), vive en Lyon desde hace doce años", "France", "Mexique"),
        ("porteño de Valparaíso (Chile)", "Chili", "Chili"),
        ("porteño (voseo)", "Argentine", "Argentine"),  # pas de mot-clé : pays de la scène
    ],
)
def test_character_origin_comes_from_the_accent(accent, scene, origin):
    assert character_origin(accent, scene) == origin


def test_national_voice_follows_the_character_origin_not_the_scene():
    """Un Vénézuélien à Ciudad de México n'a pas la voix es-MX."""
    units = valid_block().units
    rp = units[0].roleplays[0]
    character = rp.character.model_copy(
        update={"accent": "venezolano (Barquisimeto)", "voice": "es-MX-male-1"}
    )
    changed = rp.model_copy(update={"character": character, "country": "Mexique"})
    units[0] = units[0].model_copy(update={"roleplays": [changed, *units[0].roleplays[1:]]})
    assert any("voix es-MX-male-1 pour un personnage de Venezuela" in p
               for p in problems_of(block(units)))
