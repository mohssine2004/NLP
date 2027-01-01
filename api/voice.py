"""Relie l'API au service vocal local (dossier speech/)."""

import json
import urllib.request


class VoiceService:
    def __init__(self, base_url: str, timeout: float):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _call(self, path: str, body: bytes, content_type: str) -> bytes:
        request = urllib.request.Request(
            self._base_url + path, data=body, headers={"Content-Type": content_type}
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            return response.read()

    def transcribe(self, audio: bytes, language: str) -> str:
        answer = self._call(f"/transcribe?language={language}", audio, "application/octet-stream")
        text = json.loads(answer)["text"]
        if not isinstance(text, str):
            raise ValueError("Réponse inattendue du service vocal")
        return text.strip()[:1000]  # même limite qu'un message écrit

    def speak(self, text: str, language: str) -> bytes:
        body = json.dumps({"text": text, "language": language}).encode("utf-8")
        return self._call("/speak", body, "application/json")
