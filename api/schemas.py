"""Format des échanges entre la PWA et l'API (route de conversation).

Format décrit dans docs/api.md. Aucune logique n'est codée ici.

Règle centrale : le texte renvoyé au témoin vient toujours d'une fiche validée ou
d'un gabarit fixe, jamais d'un texte rédigé par le modèle de langage.
"""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

# fr : français, ar : arabe standard, ary : darija marocaine (code ISO 639-3).
Language = Literal["fr", "ar", "ary"]

ResponseKind = Literal[
    "instruction",  # une étape d'une fiche validée
    "question",  # une question fermée, par exemple quand la classification est incertaine
    "out_of_scope",  # demande hors périmètre : rappel d'appeler le 141 ou le 15
    "unavailable",  # aucune fiche validée pour ce scénario
    "end",  # fin du parcours
]


class ChatRequest(BaseModel):
    """Message envoyé par la PWA. Il contient un texte libre ou un bouton choisi."""

    model_config = ConfigDict(extra="forbid")

    session_id: UUID | None = Field(default=None, description="Absent au premier message.")
    message: str | None = Field(default=None, min_length=1, max_length=1000)
    choice_id: str | None = Field(default=None, min_length=1, max_length=64)
    step_id: str | None = Field(
        default=None, min_length=1, max_length=200, description="Étape affichée, absente s'il n'y en a pas."
    )
    sheet_id: str | None = Field(
        default=None, min_length=1, max_length=200, description="Fiche affichée, à envoyer avec step_id."
    )
    language: Language | None = Field(default=None, description="Absent si la langue n'est pas connue.")

    @model_validator(mode="after")
    def message_or_choice(self) -> Self:
        if (self.message is None) == (self.choice_id is None):
            raise ValueError("Envoyer soit message, soit choice_id.")
        return self


class SpeakRequest(BaseModel):
    """Demande de lecture à voix haute de la dernière réponse d'une session."""

    model_config = ConfigDict(extra="forbid")

    session_id: UUID


class TranscribeResponse(BaseModel):
    text: str = Field(description="Vide si aucune parole n'est entendue.")


class SummaryRequest(BaseModel):
    """Demande du bilan d'une session. La position et les observations restent sur le téléphone."""

    model_config = ConfigDict(extra="forbid")

    session_id: UUID
    language: Language = "fr"


class TimedLabel(BaseModel):
    id: str
    label: str
    time: datetime


class SummaryStep(BaseModel):
    """Étape affichée, mot pour mot, et réponse donnée."""

    time: datetime
    situation: str
    text: str
    question: str | None
    language: Language
    sheet_id: str
    sheet_version: str
    answer: str


class SummaryResponse(BaseModel):
    """Bilan pour les secours : uniquement ce qui a été choisi ou répondu, sans interprétation."""

    language: Language
    started_at: datetime
    generated_at: datetime
    situation: TimedLabel | None
    breathing: TimedLabel | None = Field(description="Dernière réponse « respire » ou « ne respire pas ».")
    steps: list[SummaryStep]


class Choice(BaseModel):
    """Bouton de réponse proposé au témoin."""

    id: str
    label: str


class EmergencyNumber(BaseModel):
    number: str
    service: str


class SheetSource(BaseModel):
    """Origine du texte affiché : fiche, étape, version et source de la fiche."""

    sheet_id: str
    sheet_version: str
    step_id: str
    source: str


class ChatResponse(BaseModel):
    """Réponse de l'API. Le texte vient d'une fiche validée ou d'un gabarit fixe."""

    session_id: UUID
    kind: ResponseKind
    language: Language
    alert: str | None = Field(default=None, description="Présent au premier message, à afficher en premier.")
    text: str
    question: str | None = Field(
        default=None, description="Question de la fiche, à afficher au-dessus des boutons."
    )
    source: SheetSource | None = None
    choices: list[Choice] = Field(default_factory=list)
    emergency_numbers: list[EmergencyNumber]

    @model_validator(mode="after")
    def instruction_has_source(self) -> Self:
        if self.kind == "instruction" and self.source is None:
            raise ValueError("Une consigne doit indiquer sa fiche, sa version et sa source.")
        return self
