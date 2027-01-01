"""Tests des renvois entre fiches, avec des fiches factices sans contenu médical."""

import json
import logging

import pytest

from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import Sheet, Step, parse_link
from ingestion.fiches import charger_fiches
from schemas import ChatRequest


def sheet(scenario, steps, **options):
    fields = {"id": f"test_{scenario}", "source": "test", "version": "0", "language": "fr", "status": "validee"}
    return Sheet(scenario=scenario, steps=steps, **fields | options)


class Store:
    """Les deux fiches utilisent les mêmes identifiants d'étapes."""

    def __init__(self, link="fiche:arret_cardiaque", **options):
        self.sheets = {
            "inconscience": sheet("inconscience", [
                Step(id="e1", text="inconscience 1", next={"respire": "e2", "ne_respire_pas": link}),
                Step(id="e2", text="inconscience 2", next={"suite": None}),
            ]),
            "arret_cardiaque": sheet("arret_cardiaque", [
                Step(id="e1", text="arret 1", next={"respire": "fiche:inconscience", "ne_respire_pas": "e2"}),
                Step(id="e2", text="arret 2", next={"suite": None}),
            ], **options),
        }

    def get(self, scenario, language):
        return self.sheets.get(scenario) if language == "fr" else None


def start(store):
    chat = ChatService(store, NoClassifier())
    return chat, chat.reply(ChatRequest(choice_id="inconscience"))


def press(chat, shown, choice):
    """Le client renvoie la fiche et l'étape affichées."""
    return chat.reply(ChatRequest(
        session_id=shown.session_id, choice_id=choice,
        step_id=shown.source.step_id, sheet_id=shown.source.sheet_id,
    ))


@pytest.mark.parametrize(("link", "text"), [
    ("fiche:arret_cardiaque", "arret 1"), ("fiche:arret_cardiaque/e2", "arret 2"),
])
def test_link_opens_the_other_sheet(link, text):
    chat, first = start(Store(link))
    reply = press(chat, first, "ne_respire_pas")
    assert (reply.kind, reply.text, reply.source.sheet_id) == ("instruction", text, "test_arret_cardiaque")


def test_lost_reply_after_a_link_never_skips_a_step():
    chat, first = start(Store())
    for _ in range(3):  # la réponse se perd : le témoin voit encore la première fiche
        reply = press(chat, first, "ne_respire_pas")
        assert reply.text == "arret 1"
    assert press(chat, first, "respire").text == "inconscience 2"  # il change d'avis
    assert len(chat.summary(first.session_id, "fr").steps) == 1


def test_links_can_go_back_and_reach_the_end():
    chat, shown = start(Store())
    for choice in ("ne_respire_pas", "respire", "ne_respire_pas", "ne_respire_pas"):
        shown = press(chat, shown, choice)
    assert shown.text == "arret 2"
    assert press(chat, shown, "suite").kind == "end"
    summary = chat.summary(shown.session_id, "fr")
    assert [s.situation for s in summary.steps][:2] == ["Inconscience", "Arrêt cardiaque"]
    assert summary.situation.id == "inconscience"  # choisie par le témoin, non déduite


@pytest.mark.parametrize("store", [Store(status="non_validee"), Store("fiche:arret_cardiaque/absente"), Store("fiche:avc")])
def test_link_without_usable_sheet_is_unavailable(store):
    chat, first = start(store)
    for _ in range(2):  # même résultat si la réponse se perd
        reply = press(chat, first, "ne_respire_pas")
        assert reply.kind == "unavailable" and "arret" not in reply.text
        assert {"141", "15"} == {n.number for n in reply.emergency_numbers}


def test_unknown_sheet_is_never_shown():
    chat, first = start(Store())
    reply = chat.reply(ChatRequest(
        session_id=first.session_id, choice_id="respire", step_id="e1", sheet_id="test_arret_cardiaque"
    ))
    assert reply.kind == "unavailable"


def test_journal_names_both_sheets(caplog):
    chat, first = start(Store())
    logger = logging.getLogger("journal")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, "journal"):
            press(chat, first, "ne_respire_pas")
    finally:
        logger.removeHandler(caplog.handler)
    entry = json.loads(caplog.records[-1].getMessage())
    assert (entry["scenario"], entry["fiche"], entry["etape"]) == ("inconscience", "test_inconscience", "e1")
    assert (entry["fiche_suivante"], entry["etape_suivante"]) == ("test_arret_cardiaque", "e1")


@pytest.mark.parametrize("target", ["fiche:", "fiche:malaise", "fiche:avc/", "fiche:inconscience", "autre"])
def test_invalid_link_is_rejected(target):
    with pytest.raises(ValueError):
        sheet("inconscience", [Step(id="e1", text="test", next={"suite": target})])


def test_parse_link():
    assert parse_link(None) is None and parse_link("e1") is None
    assert parse_link("fiche:avc/e1") == ("avc", "e1")


@pytest.mark.parametrize(("target", "error"), [
    ("fiche:avc", None), ("fiche:avc/e1", None), ("fiche:avc/e9", "étape absente"), ("fiche:brulure", "fiche absente"),
])
def test_ingestion_checks_links(tmp_path, target, error):
    for scenario, next_ in (("inconscience", target), ("avc", "null")):
        (tmp_path / f"{scenario}.yaml").write_text(
            f'identifiant: {scenario}\nscenario: {scenario}\nsource: test\nversion: "0"\nlangue: fr\n'
            "statut_validation: non_validee\nvalidateur: test\netapes:\n"
            f"  - identifiant: e1\n    texte: test\n    reponses:\n      suite: {next_}\n",
            encoding="utf-8",
        )
    if error:
        with pytest.raises(ValueError, match=error):
            charger_fiches(tmp_path)
    else:
        assert len(charger_fiches(tmp_path)) == 2
