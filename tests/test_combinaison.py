"""Tests du classifieur combiné, sans Ollama."""

import json
from pathlib import Path

import pytest

from classification import similarite
from classification.combinaison import CombinedClassifier
from classification.exemples import REPONSES, SITUATIONS, rows
from classification.ollama import OllamaClassifier
from labels import ANSWERS, OUT_OF_SCOPE, SCENARIOS, UNCERTAIN

ALLOWED = [*SCENARIOS, OUT_OF_SCOPE]


def classifier(monkeypatch, similar, llm):
    """`similar` et `llm` remplacent les deux avis ; une exception simule une panne."""
    def answer(value):
        def call(*args, **kwargs):
            if isinstance(value, Exception):
                raise value
            return value
        return call

    result = CombinedClassifier("http://127.0.0.1:1", "modele", 1, 0.5, min_answer_confidence=0.6)
    monkeypatch.setattr(result, "_embed", answer([1.0] if not isinstance(similar, Exception) else similar))
    if not isinstance(similar, Exception):
        full = {label: 0.0 for label in [*ALLOWED, UNCERTAIN]} | similar
        monkeypatch.setattr(result._similarity, "probabilities", answer(full))
    monkeypatch.setattr(OllamaClassifier, "predict", answer(llm))
    return result


DOWN = OSError("message privé")


@pytest.mark.parametrize(("similar", "llm", "expected"), [
    ({"avc": 0.9, UNCERTAIN: 0.1}, ("avc", 0.9), "avc"),
    ({"avc": 0.5, "brulure": 0.5}, ("brulure", 0.95), "brulure"),  # le modèle départage
    ({"avc": 0.5, "brulure": 0.5}, (UNCERTAIN, 0.99), UNCERTAIN),
    ({"avc": 0.95, UNCERTAIN: 0.05}, DOWN, "avc"),
    ({"avc": 0.8, UNCERTAIN: 0.2}, DOWN, UNCERTAIN),
    (DOWN, ("avc", 0.95), "avc"),
    (DOWN, ("avc", 0.8), UNCERTAIN),
])
def test_two_opinions(monkeypatch, caplog, similar, llm, expected):
    assert classifier(monkeypatch, similar, llm).classify("x", ALLOWED) == expected
    assert "message privé" not in caplog.text


def test_both_down_raises(monkeypatch):
    with pytest.raises(OSError):
        classifier(monkeypatch, DOWN, DOWN).classify("x", ALLOWED)


def test_answers_are_stricter(monkeypatch):
    result = classifier(monkeypatch, {}, ("avc", 1))
    assert result.threshold([*ANSWERS]) > result.threshold(ALLOWED)


def test_weights_match_the_examples():
    assert similarite.Similarity().hash == similarite.examples_hash()


def test_labels_outside_the_step_count_as_uncertain():
    scores = similarite.Similarity().probabilities([1.0] * 1024, ["oui", "non"])
    assert set(scores) == {"oui", "non", UNCERTAIN}
    assert sum(scores.values()) == pytest.approx(1)


def test_examples_never_contain_test_messages():
    def normalize(text):
        return " ".join(text.casefold().split())

    lines = (Path(__file__).parent / "data" / "messages.jsonl").read_text(encoding="utf-8").splitlines()
    messages = {normalize(json.loads(line)["texte"]) for line in lines}
    assert not messages & {normalize(text) for text, _ in rows(SITUATIONS) + rows(REPONSES)}
    assert set(SITUATIONS) == {*ALLOWED, UNCERTAIN} and set(REPONSES) == {*ANSWERS, UNCERTAIN}
