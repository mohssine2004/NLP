"""Vérifie le format des fiches de data/protocoles/ et leurs parcours (T11).

Utilise le lecteur YAML de api/ingestion/fiches.py (yaml.safe_load).
Les parcours sont testés sur des fiches factices au texte neutre.
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from graph.classifier import NoClassifier
from graph.service import ChatService
from ingestion.fiches import CHAMPS_OBLIGATOIRES, charger_fiches, fiche_vers_sheet, lire_fiche
from schemas import ChatRequest

PROTOCOLES = Path(__file__).parent.parent / "data" / "protocoles"

LANGUES = {"fr", "ar", "ary"}
STATUTS = {"non_validee", "en_relecture", "validee"}
SCENARIOS = {
    "arret_cardiaque",
    "etouffement",
    "hemorragie",
    "brulure",
    "inconscience",
    "avc",
}


def fiches():
    return {p.stem: lire_fiche(p) for p in sorted(PROTOCOLES.glob("*.yaml"))}


def test_six_fiches_presentes():
    assert set(fiches()) == SCENARIOS


def test_champs_obligatoires():
    for nom, fiche in fiches().items():
        for champ in CHAMPS_OBLIGATOIRES:
            assert champ in fiche, f"{nom}.yaml : champ manquant {champ}"
        for champ in CHAMPS_OBLIGATOIRES:
            if champ == "etapes":
                continue
            assert isinstance(fiche[champ], str) and fiche[champ] != "", (
                f"{nom}.yaml : {champ} doit être un texte non vide"
            )
        assert isinstance(fiche["etapes"], list), f"{nom}.yaml : etapes n'est pas une liste"


def test_identifiants_uniques_et_coherents():
    identifiants = [f["identifiant"] for f in fiches().values()]
    assert len(identifiants) == len(set(identifiants))
    for nom, fiche in fiches().items():
        assert fiche["identifiant"] == nom, f"{nom}.yaml : identifiant différent du nom de fichier"


def test_langues_et_statuts_autorises():
    for nom, fiche in fiches().items():
        assert fiche["langue"] in LANGUES, f"{nom}.yaml : langue {fiche['langue']!r} non autorisée"
        assert fiche["statut_validation"] in STATUTS, (
            f"{nom}.yaml : statut {fiche['statut_validation']!r} non autorisé"
        )


# --- T11 : parcours des fiches, sur des données factices neutres ---

FICHE_TEST = """\
identifiant: test_parcours
scenario: avc
source: source de test
version: "0.1"
langue: fr
statut_validation: non_validee
validateur: test automatique
etapes:
{etapes}
"""


def ecrire_fiche_test(dossier, etapes):
    lignes = []
    for etape in etapes:
        lignes.append(f"  - identifiant: {etape['id']}")
        lignes.append(f'    texte: "texte de test {etape["id"]}"')
        lignes.append("    reponses:")
        for reponse, cible in etape["next"].items():
            cible = "null" if cible is None else cible
            lignes.append(f"      {reponse}: {cible}")
    (dossier / "test_parcours.yaml").write_text(
        FICHE_TEST.format(etapes="\n".join(lignes)), encoding="utf-8"
    )


def parcours(sheet):
    """Parcourt toutes les branches de la fiche et vérifie qu'elles finissent."""
    par_id = {step.id: step for step in sheet.steps}
    vus = set()
    pile = [sheet.steps[0].id]
    while pile:
        etape = par_id[pile.pop()]
        if etape.id in vus:
            continue
        vus.add(etape.id)
        pile.extend(cible for cible in etape.next.values() if cible in par_id)
    inaccessibles = set(par_id) - vus
    assert not inaccessibles, f"étapes inaccessibles : {inaccessibles}"

    # Depuis chaque étape, une fin ou un renvoi reste possible : une boucle doit avoir une sortie.
    finissent = {step.id for step in sheet.steps if any(c not in par_id for c in step.next.values())}
    while True:
        nouvelles = {
            step.id for step in sheet.steps if finissent & set(step.next.values())
        } - finissent
        if not nouvelles:
            break
        finissent |= nouvelles
    sans_fin = set(par_id) - finissent
    assert not sans_fin, f"étapes sans fin possible : {sans_fin}"


def test_parcours_des_fiches_remplies():
    """Chaque fiche avec des étapes : toutes accessibles, toutes les branches finissent."""
    for fiche in charger_fiches(PROTOCOLES):
        parcours(fiche.sheet)


def test_parcours_complet_atteint_une_fin(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"oui": "etape_2", "non": "etape_3"}},
        {"id": "etape_2", "next": {"suite": "etape_3"}},
        {"id": "etape_3", "next": {"suite": None}},
    ])
    sheet = charger_fiches(tmp_path)[0].sheet

    parcours(sheet)


def test_parcours_jusqu_a_la_fin_dans_le_chat(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"oui": "etape_2", "non": "etape_3"}},
        {"id": "etape_2", "next": {"suite": "etape_3"}},
        {"id": "etape_3", "next": {"suite": None}},
    ])
    chat = ChatService(store=_StoreTest(tmp_path), classifier=NoClassifier())

    reponse = chat.reply(ChatRequest(choice_id="avc"))
    assert reponse.kind == "instruction" and "etape_1" == reponse.source.step_id
    for choix in ("oui", "suite", "suite"):
        # Le client renvoie l'étape affichée (contrat docs/api.md).
        requete = {"session_id": reponse.session_id, "choice_id": choix}
        if reponse.source:
            requete["step_id"] = reponse.source.step_id
        reponse = chat.reply(ChatRequest(**requete))
    assert reponse.kind == "end"


class _StoreTest:
    """SheetStore factice lisant la fiche YAML de test, statut non_validee force."""

    def __init__(self, dossier):
        self._sheet = charger_fiches(dossier)[0].sheet

    def get(self, scenario, language):
        if scenario != self._sheet.scenario or language != self._sheet.language:
            return None
        return self._sheet.model_copy(update={"status": "validee"})


def test_boucle_sans_sortie_detectee(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"oui": "etape_2", "non": None}},
        {"id": "etape_2", "next": {"suite": "etape_3"}},
        {"id": "etape_3", "next": {"suite": "etape_2"}},
    ])
    sheet = charger_fiches(tmp_path)[0].sheet

    with pytest.raises(AssertionError, match="sans fin"):
        parcours(sheet)


def test_etape_inaccessible_detectee(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"suite": None}},
        {"id": "etape_perdue", "next": {"suite": None}},
    ])
    sheet = charger_fiches(tmp_path)[0].sheet

    with pytest.raises(AssertionError, match="inaccessibles"):
        parcours(sheet)


def test_transition_vers_etape_inexistante_refusee(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"oui": "etape_absente"}},
    ])
    data = lire_fiche(tmp_path / "test_parcours.yaml")

    with pytest.raises(ValidationError):
        fiche_vers_sheet(data, "test_parcours.yaml")


def test_identifiant_etape_duplique_refuse(tmp_path):
    ecrire_fiche_test(tmp_path, [
        {"id": "etape_1", "next": {"suite": "etape_2"}},
        {"id": "etape_1", "next": {"suite": None}},
    ])
    data = lire_fiche(tmp_path / "test_parcours.yaml")

    with pytest.raises(ValidationError):
        fiche_vers_sheet(data, "test_parcours.yaml")
