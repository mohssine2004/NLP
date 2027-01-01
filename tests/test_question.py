"""Tests de la question affichée au-dessus des boutons, avec des textes factices."""

from uuid import UUID

import pytest
from qdrant_client import QdrantClient

from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import FakeSheetStore, Sheet, Step
from ingestion.fiches import charger_fiches
from ingestion.qdrant_store import EMBEDDING_SIZE, QdrantSheetStore, ingest
from schemas import ChatRequest

QUESTION = "[FICTIF] Question de test (avc) ?"


def sheet(status, question=None, next_=None):
    step = Step(id="e1", text="texte de test", next=next_ or {"oui": None, "non": None}, question=question)
    return Sheet(id="test", scenario="avc", source="test", version="0", language="fr", status=status, steps=[step])


@pytest.mark.parametrize("next_", [{"oui": None, "non": None}, {"oui": None}, {"non": None, "suite": None}])
def test_validated_yes_no_needs_a_question(next_):
    with pytest.raises(ValueError, match="Question manquante"):
        sheet("validee", next_=next_)
    sheet("validee", "question de test ?", next_)
    sheet("non_validee", next_=next_)  # un brouillon reste accepté, il n'est jamais affiché


def test_other_answers_do_not_need_a_question():
    sheet("validee", next_={"suite": None})
    sheet("validee", next_={"respire": None, "ne_respire_pas": None})


def test_question_is_shown_spoken_and_in_the_summary():
    chat = ChatService(FakeSheetStore(), NoClassifier())
    first = chat.reply(ChatRequest(choice_id="avc"))
    session = first.session_id
    assert first.question == QUESTION
    spoken, _ = chat.last_reply(session)
    assert spoken.endswith(f"{first.text} {QUESTION}")

    second = chat.reply(ChatRequest(session_id=session, choice_id="oui", step_id="etape_1"))
    assert second.question is None and isinstance(second.session_id, UUID)
    assert chat.summary(session, "fr").steps[0].question == QUESTION


class Embedder:
    def embed(self, texts):
        return [[1.0] * EMBEDDING_SIZE for _ in texts]


def write(folder, question):
    (folder / "avc.yaml").write_text(
        'identifiant: avc\nscenario: avc\nsource: test\nversion: "0"\nlangue: fr\nstatut_validation: non_validee\n'
        f"validateur: test\netapes:\n  - identifiant: e1\n    texte: texte de test\n{question}"
        "    reponses:\n      oui: null\n      non: null\n",
        encoding="utf-8",
    )


def test_question_goes_from_yaml_to_qdrant_unchanged(tmp_path):
    write(tmp_path, '    question: "Question  de test : « été » ?"\n')
    client = QdrantClient(":memory:")
    ingest(charger_fiches(tmp_path), client, Embedder())
    assert QdrantSheetStore(client=client).get("avc", "fr").steps[0].question == "Question  de test : « été » ?"


def test_missing_or_invalid_question_in_yaml(tmp_path, capsys):
    write(tmp_path, "")
    charger_fiches(tmp_path)
    assert "question à ajouter avant validation : e1" in capsys.readouterr().out

    write(tmp_path, '    question: ""\n')
    with pytest.raises(ValueError, match="question"):
        charger_fiches(tmp_path)
