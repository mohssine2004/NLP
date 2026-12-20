from uuid import uuid4

import pytest
from pydantic import ValidationError

from config import Settings
from schemas import ChatRequest, ChatResponse

NUMBERS = [{"number": "141", "service": "SAMU"}]


def test_settings_read_environment(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://example:1")

    assert Settings().ollama_url == "http://example:1"
    assert Settings().qdrant_url == "http://qdrant:6333"


def test_request_needs_message_or_choice():
    assert ChatRequest(message="x").choice_id is None
    assert ChatRequest(choice_id="x").message is None

    with pytest.raises(ValidationError):
        ChatRequest()
    with pytest.raises(ValidationError):
        ChatRequest(message="x", choice_id="x")


def test_request_rejects_unknown_language_and_fields():
    with pytest.raises(ValidationError):
        ChatRequest(message="x", language="en")
    with pytest.raises(ValidationError):
        ChatRequest(message="x", other="x")


def test_instruction_requires_source():
    fields = {"session_id": uuid4(), "language": "fr", "text": "x", "emergency_numbers": NUMBERS}

    assert ChatResponse(kind="question", **fields).source is None
    with pytest.raises(ValidationError):
        ChatResponse(kind="instruction", **fields)

    source = {"sheet_id": "x", "sheet_version": "1", "step_id": "x", "source": "x"}
    assert ChatResponse(kind="instruction", source=source, **fields).source.sheet_id == "x"
