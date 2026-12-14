"""API du projet NLP. Squelette : seule la route de santé existe."""

from fastapi import FastAPI

# Documentation automatique désactivée : /health est la seule route exposée.
app = FastAPI(title="NLP", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
