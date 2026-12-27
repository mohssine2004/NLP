"""Vérifie le format des fiches de data/protocoles/.

PyYAML n'est pas une dépendance du projet : on lit ici le sous-ensemble YAML
utilisé par les fiches (paires `cle: valeur`, commentaires, listes simples).
"""

from pathlib import Path

import pytest

PROTOCOLES = Path(__file__).parent.parent / "data" / "protocoles"

CHAMPS_OBLIGATOIRES = {
    "identifiant",
    "scenario",
    "source",
    "version",
    "langue",
    "statut_validation",
    "validateur",
    "etapes",
}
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


def lire_fiche(chemin):
    """Lit une fiche YAML du sous-ensemble utilisé et renvoie un dict."""
    fiche = {}
    cle_courante = None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        if ligne.startswith("- "):
            if cle_courante is None or not isinstance(fiche[cle_courante], list):
                raise ValueError(f"élément de liste sans clé parente : {ligne!r}")
            fiche[cle_courante].append(ligne[2:].strip().strip('"').strip("'"))
            continue
        if ":" not in ligne:
            raise ValueError(f"ligne invalide : {ligne!r}")
        cle, _, valeur = ligne.partition(":")
        cle = cle.strip()
        valeur = valeur.strip()
        if valeur == "":
            fiche[cle] = []
        elif valeur == "[]":
            fiche[cle] = []
        else:
            fiche[cle] = valeur.strip('"').strip("'")
        cle_courante = cle
    return fiche


def fiches():
    return {p.stem: lire_fiche(p) for p in sorted(PROTOCOLES.glob("*.yaml"))}


def test_six_fiches_presentes():
    assert set(fiches()) == SCENARIOS


def test_champs_obligatoires():
    for nom, fiche in fiches().items():
        manquants = CHAMPS_OBLIGATOIRES - set(fiche)
        assert not manquants, f"{nom}.yaml : champs manquants {manquants}"
        for champ in CHAMPS_OBLIGATOIRES - {"etapes"}:
            assert fiche[champ] != "", f"{nom}.yaml : {champ} vide"
        assert isinstance(fiche["etapes"], list), f"{nom}.yaml : etapes n'est pas une liste"


def test_identifiants_uniques_et_coherents():
    noms = list(fiches())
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
