"""Réglages de Platícame, lus depuis l'environnement (préfixe PLATICAME_) ou un fichier .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Les rôles d'IA qui appellent un LLM (voir docs/PLAN.md).
LlmRole = Literal["tutor", "corrector", "evaluator", "examiner"]


class Settings(BaseSettings):
    """Configuration globale. Chaque champ peut être surchargé par PLATICAME_<NOM_DU_CHAMP>."""

    model_config = SettingsConfigDict(
        env_prefix="PLATICAME_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Ollama
    ollama_url: str = "http://localhost:11434"
    ollama_timeout_s: float = 120.0

    # Modèle par rôle. Valeurs provisoires : à ajuster après la mise au point du tuteur.
    model_tutor: str = "qwen2.5:7b"
    model_corrector: str = "qwen2.5:14b"
    model_evaluator: str = "qwen2.5:14b"
    model_examiner: str = "qwen2.5:7b"

    # LanguageTool (service Docker, voir docker-compose.yml)
    languagetool_url: str = "http://localhost:8010"

    # Base SQLite (chemin relatif à la racine du dépôt quand on lance depuis celle-ci)
    db_path: Path = Path("data/platicame.db")

    def model_for(self, role: LlmRole) -> str:
        """Renvoie le nom du modèle Ollama à utiliser pour un rôle donné."""
        return getattr(self, f"model_{role}")


@lru_cache
def get_settings() -> Settings:
    """Renvoie les réglages (instance unique, mise en cache)."""
    return Settings()
