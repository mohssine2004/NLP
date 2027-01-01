"""Bilan pour les secours (besoin BF10), avec un format fixe et sans modèle de langage.

Il répète seulement ce que le témoin a choisi ou répondu. Rien n'est déduit : par exemple, la
conscience n'est pas devinée d'après le scénario, le témoin l'indique lui-même sur l'écran.
"""

from datetime import UTC, datetime

from labels import button_text
from schemas import Language, SummaryResponse, SummaryStep, TimedLabel

BREATHING = ("respire", "ne_respire_pas")


def build_summary(session: dict, language: Language) -> SummaryResponse:
    def timed(id_: str, time: str) -> TimedLabel:
        return TimedLabel(id=id_, label=button_text(id_, language), time=time)

    answers = session.get("answers", [])
    situation = session.get("situation")
    breathing = next((a for a in reversed(answers) if a["answer"] in BREATHING), None)
    return SummaryResponse(
        language=language,
        started_at=session["started_at"],
        generated_at=datetime.now(UTC),
        situation=timed(situation["id"], situation["time"]) if situation else None,
        breathing=timed(breathing["answer"], breathing["time"]) if breathing else None,
        steps=[
            SummaryStep(
                time=a["time"],
                situation=button_text(a["scenario"], language),
                text=a["text"],
                question=a["question"],
                language=a["language"],
                sheet_id=a["sheet_id"],
                sheet_version=a["sheet_version"],
                answer=button_text(a["answer"], language),
            )
            for a in answers
        ],
    )
