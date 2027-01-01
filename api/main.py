"""API du projet NLP : route de santé et route de conversation (docs/api.md)."""

from fastapi import FastAPI

from config import get_settings
from graph.classifier import NoClassifier
from graph.service import ChatService
from graph.sheets import EmptySheetStore, FakeSheetStore
from schemas import ChatRequest, ChatResponse

# Documentation automatique désactivée : seules les routes ci-dessous sont exposées.
app = FastAPI(title="NLP", docs_url=None, redoc_url=None, openapi_url=None)

# TODO (T06) : lire les fiches dans Qdrant. TODO (T10) : classer les messages avec Ollama.
chat_service = ChatService(
    store=FakeSheetStore() if get_settings().fake_sheets else EmptySheetStore(),
    classifier=NoClassifier(),
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    return chat_service.reply(request)
