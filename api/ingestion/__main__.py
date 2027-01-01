"""Commande d'ingestion : docker compose exec api python -m ingestion.

Aligne Qdrant sur le contenu de PROTOCOLES_DIR (monté depuis
./data/protocoles) : après l'appel, Qdrant ne contient que les fiches avec des
étapes présentes dans le dossier. Les embeddings bge-m3 passent par Ollama,
en local, et seulement s'il y a des fiches à ingérer.
"""

import os
import sys
from pathlib import Path

from config import get_settings
from ingestion.ollama import OllamaEmbedder
from ingestion.qdrant_store import synchroniser
from qdrant_client import QdrantClient


def main() -> int:
    settings = get_settings()
    dossier = Path(os.environ.get("PROTOCOLES_DIR", "/data/protocoles"))
    client = QdrantClient(url=settings.qdrant_url, timeout=30)
    # L'embedder ne fait aucun appel réseau à sa création.
    embedder = OllamaEmbedder(settings.ollama_url)
    try:
        stats = synchroniser(dossier, client, embedder)
    except Exception as error:
        # Rien n'est supprimé : la synchronisation s'arrête avant toute écriture.
        print(f"Erreur : {type(error).__name__} : {error}", file=sys.stderr)
        return 1
    print(
        f"Ingestion terminée : {stats['fiches']} fiche(s), {stats['etapes']} étape(s)."
    )
    if stats["fiches_retirees"]:
        print("Fiches retirées de Qdrant : " + ", ".join(stats["fiches_retirees"]))
    elif stats["fiches"] == 0:
        print("Aucune fiche avec des étapes : Qdrant ne contient aucune fiche.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
