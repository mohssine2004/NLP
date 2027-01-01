"""Trace anonymisée de chaque échange, une ligne JSON dans les journaux de l'API (besoin BF12).

Elle contient seulement des étiquettes et des identifiants de fiche : jamais le message du témoin,
ni l'identifiant de session, remplacé par une empreinte.
"""

import hashlib
import json
import logging
import sys
from datetime import UTC, datetime
from uuid import UUID

logger = logging.getLogger("journal")


def start_journal() -> None:
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler(sys.stdout))
        logger.setLevel(logging.INFO)
        logger.propagate = False


def record(session_id: UUID, *, button: bool, before: str | None, state: dict, kind: str) -> None:
    sheet = state.get("sheet")
    entry = {
        "heure": datetime.now(UTC).isoformat(timespec="seconds"),
        "session": hashlib.sha256(session_id.bytes).hexdigest()[:12],
        "saisie": "bouton" if button else "texte",
        "langue": state.get("language"),
        "scenario": state.get("scenario"),
        "fiche": sheet and sheet.id,
        "version": sheet and sheet.version,
        # L'étape vient de la requête : elle n'est écrite que si elle existe dans la fiche.
        "etape": before if sheet and before and sheet.step(before) else None,
        "etiquette": state.get("label"),
        "etape_suivante": state.get("step_id"),
        "reponse": kind,
    }
    logger.info(json.dumps(entry, ensure_ascii=False))
