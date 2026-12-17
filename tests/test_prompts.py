"""Tests du chargeur de prompts, sur les vrais fichiers de prompts/."""

from pathlib import Path

import pytest

from app.prompts import (
    MissingVariableError,
    PromptError,
    load_block,
    render,
    template_variables,
)


@pytest.mark.parametrize(
    ("filename", "heading", "starts_with"),
    [
        ("02_examinador.md", "Prompt système", "Eres «Profe», examinador oficial"),
        ("02_examinador.md", "1. `charla` — Conversation d'échauffement (3 min)", "SECCIÓN 1"),
        ("02_examinador.md", "5. `opinion` — Opinion et argumentation (4 min)", "SECCIÓN 5"),
        ("03_evaluador.md", "Prompt système (appel normal et examen)", "Eres el evaluador"),
        (
            "03_evaluador.md",
            "Bloc ajouté pour les examens (`examen_placement` / `examen_level_up`)",
            "ES UN EXAMEN.",
        ),
        ("03_evaluador.md", "Mode `periodo` (bulletin de la semaine ou du mois)", "Eres «Profe»"),
        ("04_tutor.md", "Prompt de base", "Eres «Profe», profesor de español"),
        ("04_tutor.md", "`free` — Conversation libre", "MODO: CONVERSACIÓN LIBRE."),
        ("04_tutor.md", "`roleplay` — Jeu de rôle (avec le bloc personnage)", "MODO: JUEGO DE ROL"),
        ("04_tutor.md", "`debate` — Débat", "MODO: DEBATE."),
        ("04_tutor.md", "`review` — Révision ciblée", "MODO: REPASO."),
        ("04_tutor.md", "`skill` — Travailler une compétence du parcours", "MODO: COMPETENCIA"),
        ("05_corrector.md", "Prompt système", "Eres un corrector experto"),
        ("05_corrector.md", "Schéma JSON de sortie", "{"),
    ],
)
def test_load_block_real_prompts(filename: str, heading: str, starts_with: str) -> None:
    block = load_block(filename, heading)
    assert block.startswith(starts_with)
    assert "```" not in block
    assert not block.endswith("\n")


def test_load_block_takes_only_the_first_block() -> None:
    # Le bloc personnage du roleplay est le second bloc de la section : il ne doit pas être pris.
    block = load_block("04_tutor.md", "`roleplay` — Jeu de rôle (avec le bloc personnage)")
    assert "PERSONAJE" not in block


def test_load_block_includes_subsections_but_stops_at_next_sibling(tmp_path: Path) -> None:
    (tmp_path / "x.md").write_text(
        "# Titre\n## A\nTexte.\n### A.1\n```\nbloc A.1\n```\n## B\n```\nbloc B\n```\n"
        "## Vide\nRien ici.\n## C\n```\n# pas un titre\n```\n",
        encoding="utf-8",
    )
    assert load_block("x.md", "A", prompts_dir=tmp_path) == "bloc A.1"
    assert load_block("x.md", "## B", prompts_dir=tmp_path) == "bloc B"
    assert load_block("x.md", "C", prompts_dir=tmp_path) == "# pas un titre"
    with pytest.raises(PromptError, match="Aucun bloc"):
        load_block("x.md", "Vide", prompts_dir=tmp_path)
    with pytest.raises(PromptError, match="introuvable"):
        load_block("x.md", "pas un titre", prompts_dir=tmp_path)


def test_load_block_errors() -> None:
    with pytest.raises(PromptError, match="Fichier"):
        load_block("inexistant.md", "Prompt système")
    with pytest.raises(PromptError, match="introuvable"):
        load_block("04_tutor.md", "Titre qui n'existe pas")


def test_render_replaces_variables() -> None:
    assert render("Hola {{nombre}}, nivel {{ nivel }}.", nombre="Léa", nivel="B1.1") == (
        "Hola Léa, nivel B1.1."
    )
    # Les variables en trop sont ignorées, les valeurs sont converties en texte.
    assert render("{{n}} min", n=20, inutile="x") == "20 min"


def test_render_detects_missing_variables() -> None:
    with pytest.raises(MissingVariableError) as exc:
        render("{{a}} {{b}} {{c}} {{a}}", b="ok")
    assert exc.value.missing == ["a", "c"]
    assert "a, c" in str(exc.value)


def test_render_does_not_reinterpret_values() -> None:
    # Une valeur qui contient {{...}} n'est pas prise pour une variable manquante.
    assert render("«{{frase}}»", frase="{{x}}") == "«{{x}}»"


def test_render_real_corrector_prompt() -> None:
    template = load_block("05_corrector.md", "Prompt système")
    assert template_variables(template) == ["nivel", "acento", "contexto", "frase", "languagetool"]
    values = {name: f"<{name}>" for name in template_variables(template)}
    text = render(template, **values)
    assert "{{" not in text
    assert "«<frase>»" in text
    # Les accolades simples du JSON d'exemple restent intactes.
    assert '{"errors": [], "goodPoints": [...]}' in text
    with pytest.raises(MissingVariableError):
        render(template, nivel="B1.1")


def test_render_real_tutor_prompt() -> None:
    template = load_block("04_tutor.md", "Prompt de base")
    names = template_variables(template)
    assert {"nombre", "nivel", "acento", "modo_correccion", "tiempo_restante"} <= set(names)
    assert "{{" not in render(template, **dict.fromkeys(names, "x"))


@pytest.mark.parametrize(
    ("template", "leftover"),
    [
        ("Hola {{}}", "{{}}"),
        ("Hola {{ x y }}", "{{ x y }}"),
        ("Hola {{bad-name}}", "{{bad-name}}"),
        ("Hola {{ }}", "{{ }}"),
    ],
)
def test_render_rejects_malformed_placeholders(template: str, leftover: str) -> None:
    with pytest.raises(MissingVariableError) as exc:
        render(template, x="1", y="2")
    assert leftover in exc.value.missing
    assert leftover in str(exc.value)


def test_render_reports_malformed_and_missing_together() -> None:
    with pytest.raises(MissingVariableError) as exc:
        render("{{a}} {{}} {{b}} {{}}", a="ok")
    assert exc.value.missing == ["{{}}", "b"]


def test_render_keeps_single_braces() -> None:
    assert render('{"k": {"n": {{n}}}} { x }', n=1) == '{"k": {"n": 1}} { x }'


def test_load_block_rejects_ambiguous_heading(tmp_path: Path) -> None:
    (tmp_path / "x.md").write_text(
        "## Doble\n```\nuno\n```\n## Otro\n```\notro\n```\n## Doble\n```\ndos\n```\n"
        "## Único\n```\nsolo\n```\n### Sub\n```\na\n```\n## Padre\n### Sub\n```\nb\n```\n",
        encoding="utf-8",
    )
    with pytest.raises(PromptError, match="ambigu"):
        load_block("x.md", "Doble", prompts_dir=tmp_path)
    # Deux titres identiques à des niveaux différents ne sont pas ambigus : le premier gagne.
    assert load_block("x.md", "Único", prompts_dir=tmp_path) == "solo"


def test_load_block_ambiguity_ignores_titles_inside_code(tmp_path: Path) -> None:
    (tmp_path / "x.md").write_text(
        "## A\n```\n## B\n```\n## B\n```\nbloc B\n```\n", encoding="utf-8"
    )
    assert load_block("x.md", "B", prompts_dir=tmp_path) == "bloc B"


def test_load_block_tilde_and_long_fences(tmp_path: Path) -> None:
    (tmp_path / "x.md").write_text(
        "## Tilde\n~~~\n# pas un titre\n```\nbloc\n~~~\n"
        "## Quatre\n````text\n```\ninterne\n```\n# pas un titre non plus\n````\n"
        "## Mixte\n~~~\nlu\n```\nencore\n~~~\n"
        "## Court\n````\nlu\n```\n## Suite\n````\n",
        encoding="utf-8",
    )
    assert load_block("x.md", "Tilde", prompts_dir=tmp_path) == "# pas un titre\n```\nbloc"
    assert load_block("x.md", "Quatre", prompts_dir=tmp_path) == (
        "```\ninterne\n```\n# pas un titre non plus"
    )
    assert load_block("x.md", "Mixte", prompts_dir=tmp_path) == "lu\n```\nencore"
    # Un ``` ne ferme pas un bloc ouvert par 4 accents graves : « ## Suite » reste dans le bloc.
    assert load_block("x.md", "Court", prompts_dir=tmp_path) == "lu\n```\n## Suite"
    with pytest.raises(PromptError, match="introuvable"):
        load_block("x.md", "Suite", prompts_dir=tmp_path)
