"""Deuxième avis sur un message : une régression logistique sur les vecteurs de bge-m3.

Un vecteur donne le sens d'un message dans les trois langues. Les poids viennent de
classification/exemples.py et sont gardés dans poids.npz. Après un changement des exemples :

    docker compose run --rm -v ./api:/app api python -m classification.similarite
"""

import hashlib
import json
from pathlib import Path

import numpy as np

from classification.exemples import REPONSES, SITUATIONS, rows
from labels import ANSWERS, UNCERTAIN

WEIGHTS = Path(__file__).with_name("poids.npz")
STEPS = {"situation": SITUATIONS, "reponse": REPONSES}
PENALTY = 1e-3
SCALE = 10.0


def examples_hash() -> str:
    """Empreinte des exemples : un test vérifie que les poids leur correspondent."""
    return hashlib.sha256(json.dumps([SITUATIONS, REPONSES]).encode()).hexdigest()


def _prepare(vectors) -> np.ndarray:
    x = np.asarray(vectors, dtype=np.float64)
    x = SCALE * x / np.linalg.norm(x, axis=1, keepdims=True)
    return np.hstack([x, np.ones((len(x), 1))])


def _softmax(scores: np.ndarray) -> np.ndarray:
    exp = np.exp(scores - scores.max(axis=1, keepdims=True))
    return exp / exp.sum(axis=1, keepdims=True)


def train(vectors, labels: list[str], names: list[str]) -> np.ndarray:
    """Descente de gradient avec des valeurs fixes : toujours le même résultat."""
    x = _prepare(vectors)
    y = np.eye(len(names))[[names.index(label) for label in labels]]
    # Pas assez petit pour converger quelle que soit l'échelle des vecteurs.
    rate = 1.0 / (0.5 * np.linalg.norm(x, 2) ** 2 / len(x) + PENALTY)
    weights = np.zeros((x.shape[1], len(names)))
    momentum = np.zeros_like(weights)
    for _ in range(1500):
        gradient = x.T @ (_softmax(x @ weights) - y) / len(x) + PENALTY * weights
        momentum = 0.9 * momentum + gradient
        weights -= rate * momentum
    return weights


class Similarity:
    def __init__(self, path: Path = WEIGHTS):
        with np.load(path) as data:
            self.hash = str(data["hash"])
            self._models = {
                step: (data[f"{step}_labels"].tolist(), data[f"{step}_weights"]) for step in STEPS
            }

    def probabilities(self, vector: list[float], allowed: list[str]) -> dict[str, float]:
        """Probabilité de chaque étiquette permise. Le reste compte comme `incertain`."""
        step = "reponse" if any(label in ANSWERS for label in allowed) else "situation"
        names, weights = self._models[step]
        scores = _softmax(_prepare([vector]) @ weights)[0].tolist()
        result = {label: 0.0 for label in [*allowed, UNCERTAIN]}
        for name, score in zip(names, scores):
            result[name if name in result else UNCERTAIN] += score
        return result


def main() -> None:
    from config import get_settings
    from ingestion.ollama import OllamaEmbedder

    embedder = OllamaEmbedder(get_settings().ollama_url)
    arrays = {"hash": np.array(examples_hash())}
    for step, groups in STEPS.items():
        texts, labels = zip(*rows(groups))
        vectors = []
        for start in range(0, len(texts), 32):
            vectors += embedder.embed(list(texts[start : start + 32]))
        names = sorted(groups)
        arrays[f"{step}_labels"] = np.array(names)
        arrays[f"{step}_weights"] = train(vectors, labels, names).astype(np.float32)
        print(f"{step} : {len(texts)} exemples.")
    np.savez_compressed(WEIGHTS, **arrays)


if __name__ == "__main__":
    main()
