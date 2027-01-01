"""Fiches lues par le graphe. Le texte d'une étape n'est jamais modifié.

Le format des étapes est une proposition pour T11 ; la lecture dans Qdrant viendra de T06.
"""

from typing import Literal, Protocol, Self

from pydantic import BaseModel, Field, model_validator

from labels import ANSWERS, CONTINUE, SCENARIOS
from schemas import Language


LINK = "fiche:"
YES_NO = {"oui", "non"}


def parse_link(target: str | None) -> tuple[str, str | None] | None:
    """Lit un renvoi « fiche:scenario » ou « fiche:scenario/etape ». None si ce n'en est pas un."""
    if target is None or not target.startswith(LINK):
        return None
    scenario, slash, step_id = target.removeprefix(LINK).partition("/")
    if scenario not in SCENARIOS or (slash and not step_id):
        raise ValueError(f"Renvoi invalide : {target}")
    return scenario, step_id or None


class Step(BaseModel):
    """Étape d'une fiche.

    `next` associe une réponse à l'étape suivante, à un renvoi vers une autre fiche, ou à None
    pour la fin. `question` est affichée au-dessus des boutons.
    """

    id: str
    text: str = Field(min_length=1)
    next: dict[str, str | None] = Field(min_length=1)
    question: str | None = Field(default=None, min_length=1)

    def needs_question(self) -> bool:
        """« Oui » ou « Non » sans question peut être compris à l'envers."""
        return self.question is None and not YES_NO.isdisjoint(self.next)


class Sheet(BaseModel):
    id: str
    scenario: str
    source: str
    version: str
    language: Language
    status: Literal["non_validee", "en_relecture", "validee"]
    steps: list[Step] = Field(min_length=1)

    @model_validator(mode="after")
    def steps_are_consistent(self) -> Self:
        ids = [step.id for step in self.steps]
        if self.scenario not in SCENARIOS:
            raise ValueError(f"Scénario inconnu : {self.scenario}")
        if len(ids) != len(set(ids)):
            raise ValueError("Deux étapes ont le même identifiant.")
        for step in self.steps:
            if self.status == "validee" and step.needs_question():
                raise ValueError(f"Question manquante pour oui/non dans {step.id}.")
            for answer, target in step.next.items():
                if answer != CONTINUE and answer not in ANSWERS:
                    raise ValueError(f"Réponse inconnue dans {step.id} : {answer}")
                link = parse_link(target)
                if link:
                    if link[0] == self.scenario:
                        raise ValueError(f"Renvoi vers la même fiche dans {step.id} : {target}")
                elif target is not None and target not in ids:
                    raise ValueError(f"Étape inconnue dans {step.id} : {target}")
        return self

    def step(self, step_id: str) -> Step | None:
        return next((step for step in self.steps if step.id == step_id), None)


class SheetStore(Protocol):
    def get(self, scenario: str, language: str) -> Sheet | None:
        """Renvoie la fiche du scénario, ou None si elle n'existe pas."""


class EmptySheetStore:
    """Aucune fiche. TODO (T06) : remplacer par la lecture dans Qdrant."""

    def get(self, scenario: str, language: str) -> Sheet | None:
        return None


class FakeSheetStore:
    """Fiches factices, sans contenu médical, pour développer l'interface et tester le graphe."""

    def get(self, scenario: str, language: str) -> Sheet | None:
        def text(number: int) -> str:
            return f"[FICTIF] Texte de test, étape {number} ({scenario})."

        first = {"oui": "etape_2", "non": "etape_3"}
        if scenario == "inconscience":  # un renvoi, pour tester le changement de fiche
            first["ne_respire_pas"] = "fiche:arret_cardiaque/etape_2"
        return Sheet(
            id=f"factice_{scenario}",
            scenario=scenario,
            source="Fiche factice, aucun contenu médical",
            version="0",
            language="fr",
            status="validee",
            steps=[
                Step(id="etape_1", text=text(1), next=first, question=f"[FICTIF] Question de test ({scenario}) ?"),
                Step(id="etape_2", text=text(2), next={CONTINUE: "etape_3"}),
                Step(id="etape_3", text=text(3), next={CONTINUE: None}),
            ],
        )
