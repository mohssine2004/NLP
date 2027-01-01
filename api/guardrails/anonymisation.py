"""Masque les données personnelles dans les journaux, avec Presidio et sans service externe.

Le message du témoin n'est jamais écrit dans les journaux. Ce masquage est une deuxième protection,
par exemple si une bibliothèque écrit une valeur dans une erreur. Il ne reconnaît pas tous les noms
de personnes : il ne suffit pas pour publier ou conserver des messages.
"""

import logging
import threading
from functools import lru_cache

import spacy
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import SpacyNlpEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

LANGUAGE = "xx"  # plusieurs langues
HIDDEN = "[message masqué]"

# Les chiffres arabes deviennent des chiffres latins, sans changer la longueur du texte.
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

PATTERNS = {
    "EMAIL": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "SESSION": r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b",
    "POSITION": r"-?\d{1,3}[.,]\d{3,}\s*[,;/ ]\s*-?\d{1,3}[.,]\d{3,}",
    "ADRESSE_IP": r"\b\d{1,3}(?:\.\d{1,3}){3}\b",
    "CIN": r"\b[A-Z]{1,2}\s?\d{5,6}\b",
    # Téléphone, carte bancaire, compte : huit chiffres ou plus, sauf une adresse IP.
    "NUMERO": r"(?<!\d)(?!\d{1,3}(?:\.\d{1,3}){3}(?![\d.]))\+?\d(?:[\s.()-]{0,2}\d){7,}(?!\d)",
    "NOM": (
        r"(?:(?<=je m['’]appelle )|(?<=mon nom est )|(?<=smiti )|(?<=smiyti )"
        r"|(?<=اسمي )|(?<=سميتي ))\w+(?:\s\w+)?"
    ),
}


class BlankNlpEngine(SpacyNlpEngine):
    """spaCy sans modèle : seules les règles ci-dessus servent, rien n'est téléchargé."""

    def __init__(self):
        super().__init__()
        self.nlp = {LANGUAGE: spacy.blank(LANGUAGE)}


@lru_cache(maxsize=1)
def _engines() -> tuple[AnalyzerEngine, AnonymizerEngine]:
    registry = RecognizerRegistry(supported_languages=[LANGUAGE])
    for entity, regex in PATTERNS.items():
        registry.add_recognizer(
            PatternRecognizer(
                supported_entity=entity,
                supported_language=LANGUAGE,
                patterns=[Pattern(entity, regex, 1.0)],
            )
        )
    analyzer = AnalyzerEngine(
        registry=registry, nlp_engine=BlankNlpEngine(), supported_languages=[LANGUAGE]
    )
    return analyzer, AnonymizerEngine()


def anonymize(text: str) -> str:
    """Remplace chaque donnée personnelle reconnue par sa catégorie, par exemple <EMAIL>."""
    analyzer, anonymizer = _engines()
    found = analyzer.analyze(text.translate(DIGITS), language=LANGUAGE)
    operators = {entity: OperatorConfig("replace", {"new_value": f"<{entity}>"}) for entity in PATTERNS}
    return anonymizer.anonymize(text, found, operators).text


_state = threading.local()


def _clean(record: logging.LogRecord) -> None:
    if record.name == "uvicorn.access":  # son format a besoin des arguments séparés
        record.args = tuple(anonymize(a) if isinstance(a, str) else a for a in record.args or ())
        return
    record.msg, record.args = anonymize(record.getMessage()), ()
    if record.exc_info:
        record.exc_text = anonymize(logging.Formatter().formatException(record.exc_info))


def protect_logs() -> None:
    """Applique le masquage à tous les journaux de l'API."""
    _engines()
    create = logging.getLogRecordFactory()
    if getattr(create, "anonymizes", False):
        return

    def factory(*args, **kwargs) -> logging.LogRecord:
        record = create(*args, **kwargs)
        # Le journal des sessions ne contient que des valeurs fixes. Presidio écrit aussi des
        # messages : sans ce drapeau, il s'appellerait lui-même.
        if record.name == "journal" or getattr(_state, "busy", False):
            return record
        _state.busy = True
        try:
            _clean(record)
        except Exception:
            record.msg, record.args, record.exc_info = HIDDEN, (), None
        finally:
            _state.busy = False
        return record

    factory.anonymizes = True
    logging.setLogRecordFactory(factory)
