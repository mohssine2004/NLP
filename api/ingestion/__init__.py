"""Ingestion des fiches : YAML -> Sheet -> embeddings bge-m3 -> Qdrant.

`python -m ingestion` (dans le conteneur api) charge les fiches de
PROTOCOLES_DIR. `QdrantSheetStore` permet au graphe de les relire.
"""
