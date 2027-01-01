"""Classification des messages avec un modèle local servi par Ollama (T10)."""

import json
import logging
import math
import urllib.request
from threading import Event, Thread

from pydantic import RootModel, StrictStr

from classification.prompt import build_messages
from labels import ANSWERS, OUT_OF_SCOPE, SCENARIOS, UNCERTAIN

logger = logging.getLogger(__name__)


class Output(RootModel[StrictStr]):
    """Seule sortie acceptée du modèle : une chaîne JSON."""


class OllamaClassifier:
    """Renvoie une étiquette de `allowed`, ou `incertain`.

    Une panne d'Ollama lève une exception : le graphe la traite comme `incertain` et le témoin
    continue avec les boutons.
    """

    def __init__(self, base_url: str, model: str, timeout: float, min_confidence: float):
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._min_confidence = min_confidence
        self._ready = False

    def classify(self, message: str, allowed: list[str]) -> str:
        label, confidence = self.predict(message, allowed, self._timeout)
        return label if confidence >= self._min_confidence else UNCERTAIN

    def predict(self, message: str, allowed: list[str], timeout: float) -> tuple[str, float]:
        """Étiquette et confiance entre 0 et 1. Une sortie invalide donne (`incertain`, 0)."""
        labels = list(dict.fromkeys([*allowed, UNCERTAIN]))
        answer = self._call(
            "/api/chat",
            timeout,
            {
                "model": self._model,
                "messages": build_messages(message, labels),
                "format": {"type": "string", "enum": labels},
                "options": {"temperature": 0, "num_predict": 20},
                "keep_alive": -1,  # le modèle reste en mémoire
                "logprobs": True,
                "stream": False,
            },
        )
        try:
            label = Output.model_validate_json(answer["message"]["content"]).root
            # Probabilité que le modèle donne à l'étiquette entière.
            confidence = math.exp(sum(token["logprob"] for token in answer["logprobs"]))
        except (KeyError, TypeError, ValueError, OverflowError):
            return UNCERTAIN, 0.0
        return (label, confidence) if label in labels else (UNCERTAIN, 0.0)

    def _call(self, path: str, timeout: float, body: dict | None = None) -> dict:
        request = urllib.request.Request(
            self._base_url + path,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())

    def warm_up(self) -> None:
        """Charge le modèle et met le prompt en cache, sauf si c'est déjà fait."""
        loaded = self._call("/api/ps", 5).get("models", [])
        if not any(model.get("name") == self._model for model in loaded):
            self._ready = False
        if not self._ready:
            # Une fois par prompt : Ollama garde les deux en cache.
            self.predict("test", [*SCENARIOS, OUT_OF_SCOPE], 120)
            self.predict("test", [*ANSWERS], 120)
            self._ready = True

    def keep_warm(self, stop: Event, interval: float = 10) -> Thread:
        """Prépare le modèle en arrière-plan, même si Ollama démarre ou redémarre plus tard."""

        def run() -> None:
            available = True
            while not stop.is_set():
                try:
                    self.warm_up()
                    available = True
                except Exception as error:
                    if available:  # une seule ligne par panne
                        logger.warning("Modèle indisponible : %s", type(error).__name__)
                    available = False
                stop.wait(interval)

        thread = Thread(target=run, name="prechauffage", daemon=True)
        thread.start()
        return thread
