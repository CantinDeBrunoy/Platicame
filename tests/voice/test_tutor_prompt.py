"""Tests de l'assemblage du prompt du tuteur depuis prompts/04_tutor.md."""

import pytest

from app.prompts import MissingVariableError
from app.voice.tutor_prompt import MODE_HEADINGS, TutorProfile, build_tutor_prompt

EXTRA = {
    "tema": "las redes sociales",
    "competencia": "contar un viaje",
    "nivel_competencia": "B1",
    "descripcion_competencia": "narrar en pasado",
    "estructuras": "pretérito e imperfecto",
    "nombre_personaje": "Lupita",
    "descripcion_personaje": "recepcionista en Oaxaca",
    "acento_personaje": "mexicano",
    "caracter": "amable",
    "situacion": "la reservación no aparece",
    "meta_alumno": "conseguir un cuarto",
    "complicaciones": "solo queda una suite",
}


@pytest.mark.parametrize("mode", sorted(MODE_HEADINGS))
def test_every_mode_renders_without_placeholders(mode: str) -> None:
    prompt = build_tutor_prompt(TutorProfile(nombre="Léa", nivel="A2.2", extra=EXTRA), mode)
    assert "{{" not in prompt and "}}" not in prompt
    assert "Léa" in prompt and "A2.2" in prompt
    assert prompt.startswith("Eres «Profe»")


def test_free_mode_contains_base_and_mode_block() -> None:
    prompt = build_tutor_prompt(TutorProfile())
    assert "MODO: CONVERSACIÓN LIBRE." in prompt
    assert "[INICIO DE LLAMADA]" in prompt  # le salut au décroché est géré par le prompt
    assert "PERSONAJE" not in prompt


def test_roleplay_adds_character_block() -> None:
    prompt = build_tutor_prompt(TutorProfile(extra=EXTRA), "roleplay")
    assert "MODO: JUEGO DE ROL" in prompt
    assert "PERSONAJE: Lupita" in prompt


def test_missing_mode_variable_is_reported() -> None:
    with pytest.raises(MissingVariableError) as exc:
        build_tutor_prompt(TutorProfile(), "debate")
    assert exc.value.missing == ["tema"]


def test_unknown_mode() -> None:
    with pytest.raises(KeyError):
        build_tutor_prompt(TutorProfile(), "exam")


def test_prompt_forbids_explicit_corrections_in_recast_mode() -> None:
    prompt = build_tutor_prompt(TutorProfile())
    assert "PROHIBIDO decir que hubo un error" in prompt
    assert "Estáis" not in prompt  # pas de vosotros dans la bouche de Profe


def test_prompt_forbids_written_laughs_and_keeps_turns_short() -> None:
    # Test humain : « jaja » lu à voix haute et tours de 4–5 phrases en B1.
    prompt = build_tutor_prompt(TutorProfile(), "free")
    assert "NUNCA escribas risas ni onomatopeyas (jaja, jeje" in prompt
    assert "En A1, A2 y B1: una o dos frases cortas, veinte palabras" in prompt


def test_prompt_explains_the_unclear_marker() -> None:
    prompt = build_tutor_prompt(TutorProfile(), "free")
    assert "El mensaje [INAUDIBLE] significa" in prompt
    assert "El mensaje [SILENCIO] significa" in prompt  # relance douce après un silence
    # 3e test humain : ne jamais écrire les marqueurs ; une question de vocabulaire porte
    # sur un mot que Profe vient de dire, même déformé par la transcription.
    assert "NUNCA los escribas en tu respuesta" in prompt
    assert "Busca en tu última frase la palabra que más se le parece" in prompt
