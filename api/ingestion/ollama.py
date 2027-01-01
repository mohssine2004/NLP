"""Embeddings locaux avec bge-m3 via Ollama. Aucun appel vers un service cloud."""

import json
import urllib.request


class OllamaEmbedder:
    """Client minimal pour POST /api/embed d'Ollama."""

    def __init__(self, base_url: str, model: str = "bge-m3", timeout: float = 120):
        self._url = base_url.rstrip("/") + "/api/embed"
        self._model = model
        self._timeout = timeout

    def embed(self, texts: list[str]) -> list[list[float]]:
        body = json.dumps({"model": self._model, "input": texts}).encode("utf-8")
        request = urllib.request.Request(
            self._url, data=body, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            data = json.loads(response.read())
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ValueError("Réponse d'embedding inattendue d'Ollama.")
        return embeddings
