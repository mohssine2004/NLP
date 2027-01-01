"""API du projet NLP : route de santé et route de conversation (docs/api.md)."""

from fastapi import FastAPI

from config import get_settings
from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import FakeSheetStore
from ingestion.qdrant_store import QdrantSheetStore
from schemas import ChatRequest, ChatResponse

# Documentation automatique désactivée : seules les routes ci-dessous sont exposées.
app = FastAPI(title="NLP", docs_url=None, redoc_url=None, openapi_url=None)

# TODO (T10) : classer les messages avec Ollama.
settings = get_settings()
chat_service = ChatService(
    store=FakeSheetStore() if settings.fake_sheets else QdrantSheetStore(settings.qdrant_url),
    classifier=NoClassifier(),
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    return chat_service.reply(request)
