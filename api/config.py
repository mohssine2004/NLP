"""Configuration de l'API, lue depuis les variables d'environnement."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Les valeurs par défaut correspondent au réseau privé de docker-compose.yml."""

    ollama_url: str = "http://ollama:11434"
    qdrant_url: str = "http://qdrant:6333"
    # Fiches factices, pour le développement uniquement.
    fake_sheets: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
