"""Tests du bilan, avec des fiches factices sans contenu médical."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

import main
from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import EmptySheetStore, FakeSheetStore, Sheet, Step
from schemas import ChatRequest


class BreathingStore:
    def get(self, scenario, language):
        return Sheet(
            id=f"test_{scenario}", scenario=scenario, source="test", version="0.3",
            language="fr", status="validee",
            steps=[
                Step(id="e1", text="texte de test 1", next={"respire": "e2", "ne_respire_pas": "e2"}),
                Step(id="e2", text="texte de test 2", next={"respire": None, "ne_respire_pas": None}),
            ],
        )


def start(store, scenario="avc"):
    chat = ChatService(store, NoClassifier())
    return chat, chat.reply(ChatRequest(choice_id=scenario)).session_id


def answer(chat, session, choice, step=None):
    return chat.reply(ChatRequest(session_id=session, choice_id=choice, step_id=step))


def test_summary_repeats_choices_and_answers():
    chat, session = start(BreathingStore())
    answer(chat, session, "ne_respire_pas", "e1")
    answer(chat, session, "respire", "e2")
    summary = chat.summary(session, "ar")

    assert summary.situation.id == "avc" and summary.situation.label == "سكتة دماغية"
    assert summary.breathing.id == "respire"  # la dernière réponse
    assert [(s.text, s.answer, s.sheet_version) for s in summary.steps] == [
        ("texte de test 1", "لا يتنفس", "0.3"),
        ("texte de test 2", "يتنفس", "0.3"),
    ]
    times = [summary.started_at, *(s.time for s in summary.steps), summary.generated_at]
    assert times == sorted(times)
    assert datetime.now(UTC) - summary.started_at < timedelta(minutes=1)


def test_nothing_is_guessed():
    chat, session = start(FakeSheetStore(), "inconscience")
    answer(chat, session, "oui", "etape_1")
    summary = chat.summary(session, "fr")

    assert summary.breathing is None
    assert "conscien" not in str(set(type(summary).model_fields))


def test_situation_is_kept_without_sheet_and_cleared_by_other_situation():
    chat, session = start(EmptySheetStore())
    assert chat.summary(session, "fr").situation.label == "AVC"

    answer(chat, session, "autre_situation")
    assert chat.summary(session, "fr").situation is None


def test_answers_of_two_situations_are_kept_apart():
    chat, session = start(FakeSheetStore())
    answer(chat, session, "oui", "etape_1")
    answer(chat, session, "autre_situation", "etape_2")
    answer(chat, session, "brulure")
    for _ in range(2):  # une réponse renvoyée n'est pas ajoutée deux fois
        answer(chat, session, "non", "etape_1")

    steps = chat.summary(session, "fr").steps
    assert [(s.situation, s.answer) for s in steps] == [("AVC", "Oui"), ("Brûlure", "Non")]


def test_route():
    client = TestClient(main.app)
    session = client.post("/chat", json={"message": "message privé"}).json()["session_id"]

    response = client.post("/summary", json={"session_id": session})
    assert response.status_code == 200 and "privé" not in response.text
    assert response.json()["situation"] is None and response.json()["steps"] == []
    assert client.post("/summary", json={"session_id": str(uuid4())}).status_code == 404
    # La position n'est jamais acceptée par l'API.
    extra = {"session_id": session, "position": "0,0"}
    assert client.post("/summary", json=extra).status_code == 422
