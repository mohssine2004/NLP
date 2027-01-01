"""Interface entre le graphe et la classification (T10)."""

from typing import Protocol

from labels import UNCERTAIN


class Classifier(Protocol):
    def classify(self, message: str, allowed: list[str]) -> str:
        """Renvoie une étiquette de `allowed`, ou `incertain`."""


class NoClassifier:
    """Sans modèle, tout message est incertain : le témoin choisit avec les boutons.

    TODO (T10) : remplacer par la classification avec Ollama.
    """

    def classify(self, message: str, allowed: list[str]) -> str:
        return UNCERTAIN
