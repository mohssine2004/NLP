"""Vérifie le format des fiches de data/protocoles/.

Utilise le lecteur YAML de api/ingestion/fiches.py (yaml.safe_load).
"""

from pathlib import Path

import pytest

from ingestion.fiches import CHAMPS_OBLIGATOIRES, lire_fiche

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
