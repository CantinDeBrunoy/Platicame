"""Construction du prompt système du tuteur à partir de prompts/04_tutor.md.

Prompt = « Prompt de base » + bloc du mode (+ bloc personnage en jeu de rôle), comme décrit
dans la section « Comment il s'utilise » du fichier de prompts.
"""

from dataclasses import asdict, dataclass, field

from app.prompts import load_block, render

TUTOR_PROMPT_FILE = "04_tutor.md"

# Titre markdown du bloc de chaque mode de conversation.
MODE_HEADINGS: dict[str, str] = {
    "free": "`free` — Conversation libre",
    "roleplay": "`roleplay` — Jeu de rôle (avec le bloc personnage)",
    "debate": "`debate` — Débat",
    "review": "`review` — Révision ciblée",
    "skill": "`skill` — Travailler une compétence du parcours",
}
CHARACTER_HEADING = "Bloc personnage"


@dataclass
class TutorProfile:
    """Variables du prompt de base. Les valeurs par défaut servent à la page de test."""

    nombre: str = "Cantin"
    acento: str = "latinoamericano neutro"
    nivel: str = "B1.1"
    objetivo: str = "conversación cotidiana"
    modo_correccion: str = "reformulacion"
    recuerdos: str = "Es la primera llamada: todavía no sabes nada de él."
    errores_recurrentes: str = "todavía ninguno"
    repasos: str = "ninguno por ahora"
    mision: str = "ninguna"
    tiempo_restante: int = 600
    # Variables propres à certains modes (tema, competencia, nombre_personaje…).
    extra: dict[str, str] = field(default_factory=dict)

    def variables(self) -> dict[str, object]:
        """Toutes les variables à injecter dans les templates."""
        values = asdict(self)
        extra = values.pop("extra")
        return {**values, **extra}


def build_tutor_prompt(profile: TutorProfile, mode: str = "free") -> str:
    """Assemble le prompt système du tuteur pour un mode donné.

    Lève KeyError si le mode est inconnu, et MissingVariableError s'il manque une variable
    propre au mode dans `profile.extra`.
    """
    if mode not in MODE_HEADINGS:
        raise KeyError(f"Mode de conversation inconnu : {mode!r}")
    variables = profile.variables()
    parts = [
        render(load_block(TUTOR_PROMPT_FILE, "Prompt de base"), **variables),
        render(load_block(TUTOR_PROMPT_FILE, MODE_HEADINGS[mode]), **variables),
    ]
    if mode == "roleplay":
        parts.append(render(load_block(TUTOR_PROMPT_FILE, CHARACTER_HEADING), **variables))
    return "\n\n".join(parts)
