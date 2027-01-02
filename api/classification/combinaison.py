"""Classification utilisée par l'API : le modèle de langage et la similarité donnent chacun un avis."""

import logging

from classification.ollama import OllamaClassifier
from classification.similarite import Similarity
from labels import ANSWERS, UNCERTAIN

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "bge-m3"
# Réglés avec tests/data/reglage.jsonl et une validation croisée, jamais avec les messages de test.
LLM_WEIGHT = 0.3
ALONE = 0.9  # confiance demandée si un seul des deux avis est disponible


class CombinedClassifier(OllamaClassifier):
    """Fait la moyenne des deux avis. Si l'un est en panne, l'autre doit être très sûr."""

    def __init__(self, *args, min_answer_confidence: float, embedding_timeout: float = 2, **kwargs):
        super().__init__(*args, **kwargs)
        self._min_answer_confidence = min_answer_confidence
        self._embedding_timeout = embedding_timeout
        self._similarity = Similarity()

    def threshold(self, allowed: list[str]) -> float:
        """Plus strict pour une réponse : elle n'est pas confirmée par un bouton."""
        answer = any(label in ANSWERS for label in allowed)
        return self._min_answer_confidence if answer else self._min_confidence

    def classify(self, message: str, allowed: list[str]) -> str:
        label, confidence = self.predict(message, allowed, self._timeout)
        return label if confidence >= self.threshold(allowed) else UNCERTAIN

    def predict(self, message: str, allowed: list[str], timeout: float) -> tuple[str, float]:
        similar = self._similar(message, allowed)
        try:
            label, confidence = super().predict(message, allowed, timeout)
        except Exception as error:
            if similar is None:
                raise
            logger.warning("Modèle de langage indisponible : %s", type(error).__name__)
            return self._alone(*max(similar.items(), key=lambda item: item[1]))
        if similar is None:
            return self._alone(label, confidence)
        others = (1 - confidence) / (len(similar) - 1)
        scores = {
            name: (1 - LLM_WEIGHT) * score + LLM_WEIGHT * (confidence if name == label else others)
            for name, score in similar.items()
        }
        return max(scores.items(), key=lambda item: item[1])

    @staticmethod
    def _alone(label: str, confidence: float) -> tuple[str, float]:
        return (label, confidence) if confidence >= ALONE else (UNCERTAIN, 0.0)

    def _similar(self, message: str, allowed: list[str]) -> dict[str, float] | None:
        try:
            vector = self._embed(message, self._embedding_timeout)
            return self._similarity.probabilities(vector, allowed)
        except Exception as error:
            # Le message du témoin ne doit pas apparaître dans les journaux.
            logger.warning("Similarité indisponible : %s", type(error).__name__)
            return None

    def _embed(self, message: str, timeout: float) -> list[float]:
        body = {"model": EMBEDDING_MODEL, "input": [message], "keep_alive": -1}
        return self._call("/api/embed", timeout, body)["embeddings"][0]

    def warm_up(self) -> None:
        if not self._ready:
            self._embed("test", 300)
        super().warm_up()
