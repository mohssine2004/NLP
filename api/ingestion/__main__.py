"""Commande d'ingestion : docker compose exec api python -m ingestion.

Lit les fiches de PROTOCOLES_DIR (monté depuis ./data/protocoles), calcule les
embeddings bge-m3 via Ollama et les enregistre dans Qdrant.
"""

import os
import sys
from pathlib import Path

from config import get_settings
from ingestion.fiches import charger_fiches
from ingestion.ollama import OllamaEmbedder
from ingestion.qdrant_store import ingest
from qdrant_client import QdrantClient


def main() -> int:
    settings = get_settings()
    dossier = Path(os.environ.get("PROTOCOLES_DIR", "/data/protocoles"))
    fiches = charger_fiches(dossier)
    if not fiches:
        print("Aucune fiche avec des étapes à ingérer.")
        return 0
    client = QdrantClient(url=settings.qdrant_url, timeout=30)
    embedder = OllamaEmbedder(settings.ollama_url)
    stats = ingest(fiches, client=client, embedder=embedder)
    print(f"Ingestion terminée : {stats['fiches']} fiche(s), {stats['etapes']} étape(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
