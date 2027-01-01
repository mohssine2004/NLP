"""Tests des routes vocales, avec un faux service vocal."""

import io
from urllib.error import HTTPError, URLError
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import main
from graph import texts
from graph.sheets import FakeSheetStore
from labels import ANSWERS, BUTTONS, SCENARIOS, TRANSLATIONS


class FakeVoice:
    def __init__(self):
        self.calls = []
        self.error = None

    def transcribe(self, audio, language):
        self.calls.append((audio, language))
        if self.error:
            raise self.error
        return "texte de test"

    def speak(self, text, language):
        self.calls.append((text, language))
        if self.error:
            raise self.error
        return b"RIFF"


@pytest.fixture
def voice(monkeypatch):
    fake = FakeVoice()
    monkeypatch.setattr(main, "voice", fake)
    return fake


client = TestClient(main.app)


def test_transcribe(voice):
    response = client.post("/transcribe?language=ary", content=b"son")

    assert response.json() == {"text": "texte de test"}
    assert voice.calls == [(b"son", "ary")]


def test_bad_recordings_are_rejected(voice):
    assert client.post("/transcribe", content=b"").status_code == 422
    assert client.post("/transcribe?language=en", content=b"x").status_code == 422
    assert client.post("/transcribe", content=b"x" * (main.MAX_AUDIO + 1)).status_code == 413
    assert voice.calls == []

    voice.error = HTTPError("http://speech", 422, "", {}, io.BytesIO())
    assert client.post("/transcribe", content=b"x").status_code == 422


def test_voice_failure_does_not_break_the_chat(voice):
    voice.error = URLError("arrêté")
    session = client.post("/chat", json={"message": "x"}).json()["session_id"]

    assert client.post("/transcribe", content=b"x").status_code == 503
    assert client.post("/speak", json={"session_id": session}).status_code == 503
    assert client.post("/chat", json={"choice_id": "avc", "session_id": session}).status_code == 200


def test_only_the_last_reply_is_read_aloud(voice, monkeypatch):
    first = client.post("/chat", json={"message": "message privé", "language": "ar"}).json()
    response = client.post("/speak", json={"session_id": first["session_id"]})

    assert response.content == b"RIFF" and response.headers["content-type"] == "audio/wav"
    assert voice.calls == [(f"{texts.ALERT['ar']} {texts.ASK_SCENARIO['ar']}", "ar")]
    assert client.post("/speak", json={"session_id": str(uuid4())}).status_code == 404
    extra = {"session_id": first["session_id"], "text": "texte libre"}
    assert client.post("/speak", json=extra).status_code == 422


@pytest.mark.parametrize("language", ["ar", "ary"])
def test_everything_is_translated(language):
    assert set(TRANSLATIONS[language]) == {*SCENARIOS, *ANSWERS, *BUTTONS}
    fixed = [value for value in vars(texts).values() if isinstance(value, dict) and "fr" in value]
    assert len(fixed) == 7
    for text in fixed:
        assert text[language] != text["fr"]
        for part in ("141", "15", "{scenario}"):
            assert (part in text[language]) == (part in text["fr"])


def test_reply_uses_one_language():
    fixed = client.post("/chat", json={"message": "x", "language": "ary"}).json()
    assert fixed["language"] == "ary" and fixed["alert"] == texts.ALERT["ary"]
    assert fixed["choices"][0]["label"] == TRANSLATIONS["ary"]["arret_cardiaque"]

    # La fiche factice existe seulement en français : toute la réponse est en français.
    chat = main.ChatService(FakeSheetStore(), main.classifier)
    reply = chat.reply(main.ChatRequest(choice_id="avc", language="ary"))
    assert reply.language == "fr" and reply.alert == texts.ALERT["fr"]
    assert [choice.label for choice in reply.choices] == ["Oui", "Non", "Autre situation"]
