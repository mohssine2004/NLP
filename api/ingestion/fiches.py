"""Lecture des fiches YAML de data/protocoles/ vers le modèle Sheet.

Le texte des étapes n'est jamais modifié : il est recopié tel quel depuis la
fiche, elle-même recopiée par Hiba depuis les sources officielles.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from graph.sheets import Sheet, Step, parse_link
from labels import ANSWERS, CONTINUE

CHAMPS_OBLIGATOIRES = (
    "identifiant",
    "scenario",
    "source",
    "version",
    "langue",
    "statut_validation",
    "validateur",
    "etapes",
)

# Réponses permises dans une étape : ANSWERS de labels.py, plus « suite ».
REPONSES = set(ANSWERS) | {CONTINUE}


@dataclass
class FicheChargee:
    """Une fiche avec des étapes, prête à être ingérée."""

    sheet: Sheet
    validateur: str


def _exiger(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _texte(value: Any, champ: str, ou: str) -> str:
    _exiger(isinstance(value, str) and value != "", f"{ou} : {champ} doit être un texte non vide.")
    return value


def lire_fiche(chemin: Path) -> dict:
    """Lit un fichier YAML et vérifie la présence des champs obligatoires."""
    data = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    _exiger(isinstance(data, dict), f"{chemin.name} : la fiche doit être un objet YAML.")
    manquants = [champ for champ in CHAMPS_OBLIGATOIRES if champ not in data]
    _exiger(not manquants, f"{chemin.name} : champs manquants {manquants}.")
    return data


def _etape_brute(etape: Any, index: int, nom: str) -> Step:
    ou = f"{nom} : étape {index}"
    _exiger(isinstance(etape, dict), f"{ou} doit être un objet.")
    _exiger(
        set(etape) - {"question"} == {"identifiant", "texte", "reponses"},
        f"{ou} : clés attendues identifiant, texte, reponses, et question si besoin.",
    )
    step_id = _texte(etape["identifiant"], "identifiant", ou)
    texte = _texte(etape["texte"], "texte", ou)
    reponses = etape["reponses"]
    _exiger(isinstance(reponses, dict) and reponses, f"{ou} : reponses doit être une liste non vide.")
    suivant = {}
    for reponse, cible in reponses.items():
        _exiger(
            isinstance(reponse, str) and reponse in REPONSES,
            f"{ou} : réponse inconnue {reponse!r}.",
        )
        if cible is not None:
            cible = _texte(cible, f"cible de {reponse!r}", ou)
        suivant[reponse] = cible
    question = _texte(etape["question"], "question", ou) if "question" in etape else None
    return Step(id=step_id, text=texte, next=suivant, question=question)


def fiche_vers_sheet(data: dict, nom: str = "fiche") -> Sheet:
    """Convertit le dictionnaire YAML en Sheet. Leve ValueError si invalide."""
    for champ in ("identifiant", "scenario", "source", "langue", "statut_validation", "validateur"):
        _texte(data[champ], champ, nom)
    # YAML lit « 0.1 » sans guillemets comme un nombre : la version doit rester un texte.
    _texte(data["version"], "version", nom)
    _exiger(
        isinstance(data["etapes"], list),
        f"{nom} : etapes doit être une liste.",
    )
    steps = [_etape_brute(etape, i, nom) for i, etape in enumerate(data["etapes"], start=1)]
    return Sheet(
        id=data["identifiant"],
        scenario=data["scenario"],
        source=data["source"],
        version=data["version"],
        language=data["langue"],
        status=data["statut_validation"],
        steps=steps,
    )


def charger_fiches(dossier: Path) -> list[FicheChargee]:
    """Charge toutes les fiches du dossier. Les fiches sans étape sont ignorées."""
    fiches = []
    for chemin in sorted(dossier.glob("*.yaml")):
        data = lire_fiche(chemin)
        if not data["etapes"]:
            print(f"{chemin.name} : aucune étape, fiche ignorée.")
            continue
        sheet = fiche_vers_sheet(data, chemin.name)
        sans_question = [step.id for step in sheet.steps if step.needs_question()]
        if sans_question:
            print(f"{chemin.name} : question à ajouter avant validation : {', '.join(sans_question)}.")
        fiches.append(FicheChargee(sheet=sheet, validateur=data["validateur"]))
    _verifier_renvois([fiche.sheet for fiche in fiches])
    return fiches


def _verifier_renvois(sheets: list[Sheet]) -> None:
    """Un renvoi doit mener à une fiche présente, dans la même langue ou en français."""
    for sheet in sheets:
        for step in sheet.steps:
            for renvoi in filter(None, map(parse_link, step.next.values())):
                scenario, step_id = renvoi
                cibles = [
                    s for s in sheets if s.scenario == scenario and s.language in (sheet.language, "fr")
                ]
                ou = f"{sheet.id}, étape {step.id}"
                _exiger(bool(cibles), f"{ou} : renvoi vers une fiche absente {scenario!r}.")
                _exiger(
                    step_id is None or all(cible.step(step_id) for cible in cibles),
                    f"{ou} : renvoi vers une étape absente {step_id!r} de {scenario!r}.",
                )
