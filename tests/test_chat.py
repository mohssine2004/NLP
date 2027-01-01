"""Tests de l'arbre de décision, avec des fiches factices sans contenu médical."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import main
from graph import texts
from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import EmptySheetStore, FakeSheetStore, Sheet
from labels import SCENARIOS
from schemas import ChatRequest


class FixedClassifier:
    """Faux modèle : renvoie toujours la même valeur et note ce qui lui est proposé."""

    def __init__(self, label):
        self.label = label
        self.allowed = []

    def classify(self, message, allowed):
        self.allowed.append(allowed)
        return self.label


class Broken:
    def classify(self, message, allowed):
        raise ConnectionError(message)

    def get(self, scenario, language):
        raise ConnectionError


def service(store=None, classifier=None, **options):
    return ChatService(store or FakeSheetStore(), classifier or NoClassifier(), **options)


def send(chat, session_id=None, **fields):
    return chat.reply(ChatRequest(session_id=session_id, **fields))


def ids(response):
    return [choice.id for choice in response.choices]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_each_scenario_runs_from_alert_to_end(scenario):
    chat = service()

    first = send(chat, message="x")
    assert first.alert == texts.ALERT["fr"]
    assert first.kind == "question" and ids(first) == list(SCENARIOS)

    step = send(chat, first.session_id, choice_id=scenario)
    assert step.alert is None
    assert step.source.sheet_id == f"factice_{scenario}"
    steps = [step.source.step_id]
    for choice in ("oui", "suite"):
        step = send(chat, first.session_id, choice_id=choice, step_id=steps[-1])
        steps.append(step.source.step_id)
    assert steps == ["etape_1", "etape_2", "etape_3"]

    assert send(chat, first.session_id, choice_id="suite", step_id="etape_3").kind == "end"


def test_resending_after_a_lost_reply_never_skips_a_step():
    chat = service()
    session = send(chat, choice_id="avc").session_id

    for step, choice, expected in (("etape_1", "oui", "etape_2"), ("etape_2", "suite", "etape_3")):
        for _ in range(3):
            response = send(chat, session, choice_id=choice, step_id=step)
            assert response.source.step_id == expected
    for _ in range(2):
        assert send(chat, session, choice_id="suite", step_id="etape_3").kind == "end"
    answers = chat._sessions[session][1]["answers"]
    assert [(answer["step_id"], answer["answer"]) for answer in answers] == [
        ("etape_1", "oui"), ("etape_2", "suite"), ("etape_3", "suite")
    ]


def test_changed_answer_after_a_lost_reply_follows_the_new_branch():
    chat = service()
    session = send(chat, choice_id="avc").session_id
    send(chat, session, choice_id="oui", step_id="etape_1")

    assert send(chat, session, choice_id="non", step_id="etape_1").source.step_id == "etape_3"


def test_resending_a_scenario_or_other_situation():
    chat = service()
    session = send(chat, message="x").session_id

    for _ in range(2):
        assert send(chat, session, choice_id="avc").source.step_id == "etape_1"
    for _ in range(2):
        response = send(chat, session, choice_id="autre_situation", step_id="etape_1")
        assert ids(response) == list(SCENARIOS)


def test_unknown_step_is_never_shown():
    chat = service()
    session = send(chat, choice_id="avc").session_id

    assert send(chat, session, choice_id="oui", step_id="inconnue").kind == "unavailable"


def test_answer_selects_the_branch():
    chat = service()
    session = send(chat, choice_id="brulure").session_id

    assert send(chat, session, choice_id="non", step_id="etape_1").source.step_id == "etape_3"


def test_step_text_is_exact():
    response = send(service(), choice_id="avc")

    assert response.alert == texts.ALERT["fr"]
    assert response.text == FakeSheetStore().get("avc", "fr").steps[0].text


def test_classifier_label_needs_a_confirmation():
    chat = service(classifier=FixedClassifier("brulure"))

    session = send(chat, message="x").session_id
    for _ in range(2):  # répéter le message ne lance pas non plus le scénario
        response = send(chat, session, message="x")
        assert response.kind == "question" and response.source is None
        assert response.text == texts.CONFIRM_SCENARIO["fr"].format(scenario="Brûlure")
        assert ids(response) == ["brulure", "autre_situation"]

    assert ids(send(chat, session, choice_id="autre_situation")) == list(SCENARIOS)
    assert send(chat, session, choice_id="brulure").source.sheet_id == "factice_brulure"


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_first_message_gives_alert_and_confirmation(scenario):
    response = send(service(classifier=FixedClassifier(scenario)), message="x")

    assert response.alert == texts.ALERT["fr"] and ids(response) == [scenario, "autre_situation"]


@pytest.mark.parametrize("output", ["texte inventé par le modèle", "suite", "oui", None])
def test_unexpected_model_output_is_never_shown(output):
    response = send(service(classifier=FixedClassifier(output)), message="x")

    assert response.kind == "question" and response.text == texts.ASK_SCENARIO["fr"]


def test_model_cannot_skip_a_step():
    classifier = FixedClassifier("suite")
    chat = service(classifier=classifier)
    session = send(chat, choice_id="avc").session_id
    send(chat, session, choice_id="oui", step_id="etape_1")

    response = send(chat, session, message="x", step_id="etape_2")
    assert response.kind == "question" and ids(response) == ["suite", "autre_situation"]
    assert send(chat, session, choice_id="suite", step_id="etape_2").source.step_id == "etape_3"
    assert all("suite" not in allowed for allowed in classifier.allowed)


def test_unclear_answer_keeps_the_step():
    chat = service()
    session = send(chat, choice_id="avc").session_id

    for fields in ({"message": "x"}, {"choice_id": "saigne"}):
        response = send(chat, session, step_id="etape_1", **fields)
        assert response.kind == "question" and ids(response) == ["oui", "non", "autre_situation"]
    assert send(chat, session, choice_id="oui", step_id="etape_1").source.step_id == "etape_2"


def test_other_situation_restarts_the_choice():
    chat = service()
    session = send(chat, choice_id="avc").session_id

    response = send(chat, session, choice_id="autre_situation", step_id="etape_1")
    assert ids(response) == list(SCENARIOS)
    assert send(chat, session, choice_id="brulure").source.sheet_id == "factice_brulure"


def test_out_of_scope():
    response = send(service(classifier=FixedClassifier("hors_perimetre")), message="x")

    assert response.kind == "out_of_scope" and response.alert == texts.ALERT["fr"]


def test_emergency_numbers_survive_failures(caplog):
    response = send(service(classifier=Broken()), message="message privé")
    assert response.kind == "question"
    assert "message privé" not in caplog.text

    for store in (Broken(), EmptySheetStore()):
        response = send(service(store=store), choice_id="avc")
        assert response.kind == "unavailable" and response.alert == texts.ALERT["fr"]
        assert [n.number for n in response.emergency_numbers] == ["141", "15"]


@pytest.mark.parametrize("status", ["non_validee", "en_relecture"])
def test_unvalidated_sheet_is_never_shown(status):
    class Store(FakeSheetStore):
        def get(self, scenario, language):
            return super().get(scenario, language).model_copy(update={"status": status})

    assert send(service(store=Store()), choice_id="avc").kind == "unavailable"


def test_missing_language_falls_back_to_french():
    class FrenchOnly(FakeSheetStore):
        def get(self, scenario, language):
            return super().get(scenario, language) if language == "fr" else None

    response = send(service(store=FrenchOnly()), choice_id="avc", language="ary")
    assert response.kind == "instruction" and response.language == "fr"


def test_unknown_or_expired_session_restarts_with_alert():
    unknown = uuid4()
    response = send(service(), unknown, choice_id="avc")
    assert response.alert and response.session_id != unknown

    chat = service(ttl_seconds=0)
    session = send(chat, choice_id="avc").session_id
    assert send(chat, session, choice_id="oui", step_id="etape_1").alert


def test_sessions_are_limited_and_store_no_message():
    chat = service(max_sessions=2)
    sessions = [send(chat, message="message privé").session_id for _ in range(3)]

    assert list(chat._sessions) == sessions[1:]
    assert "message privé" not in str(chat._sessions)


@pytest.mark.parametrize("next_", [{"oui": "absente"}, {"inconnue": None}, {}])
def test_invalid_sheet_is_rejected(next_):
    sheet = FakeSheetStore().get("avc", "fr").model_dump()
    sheet["steps"][0]["next"] = next_

    with pytest.raises(ValidationError):
        Sheet.model_validate(sheet)


def test_chat_route():
    client = TestClient(main.app)

    response = client.post("/chat", json={"message": "x"})
    assert response.status_code == 200
    assert response.json()["alert"] == texts.ALERT["fr"]
    assert client.post("/chat", json={}).status_code == 422
