"""Tests des garde-fous : masquage des journaux et trace anonymisée. Données inventées."""

import json
import logging

import pytest

from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import FakeSheetStore
from guardrails import anonymisation
from guardrails.anonymisation import HIDDEN, anonymize, protect_logs
from schemas import ChatRequest


@pytest.mark.parametrize(
    ("text", "secret", "category"),
    [
        ("appelle 06 12 34 56 78 vite", "12 34", "NUMERO"),
        ("06.12.34.56.78", "12.34", "NUMERO"),
        ("tel +212612345678", "612345678", "NUMERO"),
        ("رقمي ٠٦١٢٣٤٥٦٧٨", "٠٦١٢٣٤٥٦٧٨", "NUMERO"),
        ("carte 1234-5678-9012-3456", "5678", "NUMERO"),
        ("écrire à test.nom@example.com", "example", "EMAIL"),
        ("CIN AB123456", "123456", "CIN"),
        ("je suis à 35.76720, -5.79980", "35.767", "POSITION"),
        ("client 192.168.1.20", "192.168", "ADRESSE_IP"),
        ("session 3f8c2a52-6a1e-4c3b-9f7e-2d6b1c0a9e14", "6a1e", "SESSION"),
        ("Je m'appelle Prenom Nom", "Prenom", "NOM"),
        ("smiti Prenom", "Prenom", "NOM"),
        ("سميتي فلان", "فلان", "NOM"),
    ],
)
def test_personal_data_is_masked(text, secret, category):
    masked = anonymize(text)

    assert secret not in masked and f"<{category}>" in masked


@pytest.mark.parametrize(
    "text", ["Appelez le 141 ou le 15.", "POST /chat 200 en 1.37 s", "ما كيتنفسش", "version 0.1, étape 12"]
)
def test_ordinary_text_is_unchanged(text):
    assert anonymize(text) == text


@pytest.fixture
def protected_logs():
    original = logging.getLogRecordFactory()
    protect_logs()
    yield
    logging.setLogRecordFactory(original)


def test_logs_are_masked(protected_logs, caplog):
    logger = logging.getLogger("bibliotheque")
    logger.error("valeur %s", "0612345678")
    try:
        raise ValueError("adresse test@example.com")
    except ValueError:
        logger.exception("échec")

    assert "0612345678" not in caplog.text and "<NUMERO>" in caplog.text
    assert "test@example.com" not in caplog.text and "ValueError" in caplog.text


def test_access_log_keeps_its_arguments(protected_logs, caplog):
    logging.getLogger("uvicorn.access").warning(
        '%s - "%s %s HTTP/%s" %d', "10.0.0.5:1234", "GET", "/health", "1.1", 200
    )

    assert caplog.records[-1].args[1:] == ("GET", "/health", "1.1", 200)
    assert "10.0.0.5" not in caplog.text


def test_log_is_hidden_when_masking_fails(protected_logs, caplog, monkeypatch):
    monkeypatch.setattr(anonymisation, "anonymize", lambda text: 1 / 0)
    logging.getLogger("x").error("valeur privée")

    assert "valeur privée" not in caplog.text and HIDDEN in caplog.text


def test_journal_has_no_personal_data(caplog):
    caplog.set_level(logging.INFO, "journal")
    chat = ChatService(FakeSheetStore(), NoClassifier())
    session = chat.reply(ChatRequest(message="message privé")).session_id
    chat.reply(ChatRequest(session_id=session, choice_id="avc"))
    chat.reply(ChatRequest(session_id=session, choice_id="oui", step_id="etape_1"))
    chat.reply(ChatRequest(session_id=session, choice_id="texte libre", step_id="donnée privée"))

    logs = [json.loads(r.getMessage()) for r in caplog.records if r.name == "journal"]
    assert [entry["saisie"] for entry in logs] == ["texte", "bouton", "bouton", "bouton"]
    assert len({entry["session"] for entry in logs}) == 1
    step = logs[2]
    assert (step["scenario"], step["etape"], step["etiquette"], step["etape_suivante"]) == (
        "avc", "etape_1", "oui", "etape_2",
    )
    assert step["fiche"] == "factice_avc" and step["version"] == "0"
    for secret in ("privé", "texte libre", str(session)):
        assert secret not in json.dumps(logs, ensure_ascii=False)
