"""Vérifie le jeu de messages de test (T04). Ne mesure pas la classification (T10)."""

import json
import unicodedata
from collections import Counter
from pathlib import Path

import pytest

from labels import ANSWERS, OUT_OF_SCOPE, SCENARIOS, UNCERTAIN

FILE = Path(__file__).parent / "data" / "messages.jsonl"
FIELDS = {"texte", "langue", "ecriture", "etape", "etiquette", "relu"}
CASES = [("fr", "latine"), ("ar", "arabe"), ("ary", "arabe"), ("ary", "latine")]
LABELS = {
    "scenario": {*SCENARIOS, UNCERTAIN, OUT_OF_SCOPE},
    "reponse": {*ANSWERS, UNCERTAIN},
}

MESSAGES = [json.loads(line) for line in FILE.read_text(encoding="utf-8").splitlines()]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def count(case: tuple[str, str], step: str) -> Counter:
    return Counter(
        m["etiquette"]
        for m in MESSAGES
        if (m["langue"], m["ecriture"]) == case and m["etape"] == step
    )


def test_fields_and_values():
    for number, message in enumerate(MESSAGES, start=1):
        assert set(message) == FIELDS, f"ligne {number}"
        assert isinstance(message["texte"], str), f"ligne {number}"
        assert 1 <= len(message["texte"].strip()) <= 1000, f"ligne {number}"
        assert (message["langue"], message["ecriture"]) in CASES, f"ligne {number}"
        assert message["etape"] in LABELS, f"ligne {number}"
        assert message["etiquette"] in LABELS[message["etape"]], f"ligne {number}"
        assert isinstance(message["relu"], bool), f"ligne {number}"


def test_script_matches_text():
    for number, message in enumerate(MESSAGES, start=1):
        arabic = any("\u0600" <= char <= "\u06ff" for char in message["texte"])
        assert arabic == (message["ecriture"] == "arabe"), f"ligne {number}"


def test_no_duplicates():
    counts = Counter(normalize(m["texte"]) for m in MESSAGES)
    assert [text for text, total in counts.items() if total > 1] == []


@pytest.mark.parametrize("case", CASES)
def test_every_case_is_covered(case):
    scenarios = count(case, "scenario")
    answers = count(case, "reponse")
    assert all(scenarios[label] >= 5 for label in SCENARIOS)
    assert all(answers[label] >= 3 for label in ANSWERS)
    assert scenarios[UNCERTAIN] and scenarios[OUT_OF_SCOPE] and answers[UNCERTAIN]
