"""Mesure la classification avec le vrai modèle et les messages de T04. N'est pas lancé par pytest.

    docker compose run --rm --no-deps -e PYTHONPATH=/app -v ./tests:/tests api \\
        python /tests/evaluer_classification.py

Compter environ 5 minutes sur CPU. Affiche les résultats en Markdown (docs/classification.md).
"""

import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from classification.combinaison import CombinedClassifier
from config import get_settings
from labels import ANSWERS, OUT_OF_SCOPE, SCENARIOS, UNCERTAIN

FILE = Path(__file__).parent / "data" / "messages.jsonl"
ALLOWED = {"scenario": [*SCENARIOS, OUT_OF_SCOPE], "reponse": [*ANSWERS]}
CASES = {
    ("fr", "latine"): "Français",
    ("ar", "arabe"): "Arabe",
    ("ary", "arabe"): "Darija, lettres arabes",
    ("ary", "latine"): "Darija, lettres latines",
}


def is_dangerous(row: dict) -> bool:
    """Étiquette fausse qui fait avancer le témoin, au lieu d'une question avec des boutons."""
    return row["obtenue"] != row["etiquette"] and row["obtenue"] not in (UNCERTAIN, OUT_OF_SCOPE)


def line(name: str, rows: list[dict]) -> str:
    correct = sum(row["obtenue"] == row["etiquette"] for row in rows)
    dangerous = sum(map(is_dangerous, rows))
    return f"| {name} | {correct}/{len(rows)} | {correct / len(rows):.0%} | {dangerous} |"


def table(title: str, groups: dict[str, list[dict]]) -> None:
    print(f"\n| {title} | Justes | Taux | Erreurs graves |\n| --- | --- | --- | --- |")
    for name, rows in groups.items():
        print(line(name, rows))


def main() -> None:
    settings = get_settings()
    classifier = CombinedClassifier(
        settings.ollama_url,
        settings.classifier_model,
        settings.classifier_timeout,
        settings.classifier_min_confidence,
        min_answer_confidence=settings.classifier_min_answer_confidence,
        embedding_timeout=120,
    )
    rows = [json.loads(text) for text in FILE.read_text(encoding="utf-8").splitlines()]
    rows = [row for row in rows if row["relu"]]
    classifier.warm_up()
    for number, row in enumerate(rows, start=1):
        start = time.perf_counter()
        # Long délai ici : la justesse ne doit pas dépendre de la charge de la machine.
        label, row["confiance"] = classifier.predict(row["texte"], ALLOWED[row["etape"]], 120)
        row["temps"] = time.perf_counter() - start
        row["brute"] = label
        sure = row["confiance"] >= classifier.threshold(ALLOWED[row["etape"]])
        row["obtenue"] = label if sure else UNCERTAIN
        if number % 20 == 0:
            print(f"{number}/{len(rows)}", file=sys.stderr, flush=True)

    print(f"Modèle : {settings.classifier_model}, {len(rows)} messages relus")
    for step in ALLOWED:
        part = [row for row in rows if row["etape"] == step]
        by_case = {
            name: [row for row in part if (row["langue"], row["ecriture"]) == case]
            for case, name in CASES.items()
        }
        table(f"Étape {step}, par langue", {"Ensemble": part} | by_case)
        labels = dict.fromkeys(row["etiquette"] for row in part)
        by_label = {name: [r for r in part if r["etiquette"] == name] for name in labels}
        table(f"Étape {step}, par étiquette attendue", by_label)
        print("\n| Attendue | Obtenue | Nombre | Grave |\n| --- | --- | --- | --- |")
        errors = Counter(
            (row["etiquette"], row["obtenue"], "oui" if is_dangerous(row) else "non")
            for row in part
            if row["obtenue"] != row["etiquette"]
        )
        for (expected, got, severe), total in errors.most_common():
            print(f"| {expected} | {got} | {total} | {severe} |")
        print("\n| Confiance minimale | Justes | Erreurs graves |\n| --- | --- | --- |")
        for threshold in (0, 0.4, 0.5, 0.6, 0.7, 0.8):
            simulated = [
                row | {"obtenue": row["brute"] if row["confiance"] >= threshold else UNCERTAIN}
                for row in part
            ]
            correct = sum(row["obtenue"] == row["etiquette"] for row in simulated)
            print(f"| {threshold} | {correct}/{len(part)} | {sum(map(is_dangerous, simulated))} |")

    times = sorted(row["temps"] for row in rows)
    late = sum(t > settings.classifier_timeout for t in times)
    print(
        f"\nTemps : médiane {statistics.median(times):.2f} s, 95 % sous "
        f"{times[int(len(times) * 0.95)]:.2f} s, maximum {times[-1]:.2f} s, "
        f"{late} au-delà du délai de {settings.classifier_timeout:g} s"
    )


if __name__ == "__main__":
    main()
