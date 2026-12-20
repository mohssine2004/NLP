"""API du projet NLP. Seule la route de santé existe pour le moment.

Le format de la future route de conversation est décrit dans schemas.py et docs/api.md.
"""

from fastapi import FastAPI

# Documentation automatique désactivée : /health est la seule route exposée.
app = FastAPI(title="NLP", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
