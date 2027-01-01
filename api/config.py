"""Configuration de l'API, lue depuis les variables d'environnement."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Les valeurs par défaut correspondent au réseau privé de docker-compose.yml."""

    ollama_url: str = "http://ollama:11434"
    qdrant_url: str = "http://qdrant:6333"
    # Modèle qui choisit une étiquette (docs/classification.md).
    classifier_model: str = "qwen2.5:3b"
    # Délai maximal d'une classification, en secondes. L'écran abandonne après 10 s.
    classifier_timeout: float = Field(default=6, gt=0, lt=10)
    # En dessous de cette confiance (0 à 1), l'étiquette devient `incertain`.
    classifier_min_confidence: float = Field(default=0.7, ge=0, le=1)
    # Fiches factices, pour le développement uniquement.
    fake_sheets: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
