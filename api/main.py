"""API du projet NLP : route de santé et route de conversation (docs/api.md)."""

from contextlib import asynccontextmanager
from threading import Event

from fastapi import FastAPI

from classification.ollama import OllamaClassifier
from config import get_settings
from graph.service import ChatService
from graph.sheets import FakeSheetStore
from ingestion.qdrant_store import QdrantSheetStore
from schemas import ChatRequest, ChatResponse

settings = get_settings()
classifier = OllamaClassifier(
    settings.ollama_url,
    settings.classifier_model,
    settings.classifier_timeout,
    settings.classifier_min_confidence,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Charge le modèle en arrière-plan : l'API démarre sans l'attendre."""
    stop = Event()
    classifier.keep_warm(stop)
    yield
    stop.set()


# Documentation automatique désactivée : seules les routes ci-dessous sont exposées.
app = FastAPI(title="NLP", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

chat_service = ChatService(
    store=FakeSheetStore() if settings.fake_sheets else QdrantSheetStore(settings.qdrant_url),
    classifier=classifier,
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    return chat_service.reply(request)
