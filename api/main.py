"""API du projet NLP : route de santé et route de conversation (docs/api.md)."""

import logging
from contextlib import asynccontextmanager
from threading import Event
from urllib.error import HTTPError

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from classification.combinaison import CombinedClassifier
from config import get_settings
from graph.service import ChatService
from graph.sheets import FakeSheetStore
from guardrails.anonymisation import protect_logs
from guardrails.journal import start_journal
from ingestion.qdrant_store import QdrantSheetStore
from schemas import (
    ChatRequest,
    ChatResponse,
    Language,
    SpeakRequest,
    SummaryRequest,
    SummaryResponse,
    TranscribeResponse,
)
from voice import VoiceService

logger = logging.getLogger(__name__)

MAX_AUDIO = 4 * 1024 * 1024  # environ 30 secondes, même sans compression

settings = get_settings()
voice = VoiceService(settings.speech_url, settings.speech_timeout)
classifier = CombinedClassifier(
    settings.ollama_url,
    settings.classifier_model,
    settings.classifier_timeout,
    settings.classifier_min_confidence,
    min_answer_confidence=settings.classifier_min_answer_confidence,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Charge le modèle en arrière-plan : l'API démarre sans l'attendre."""
    protect_logs()
    start_journal()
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


@app.post("/summary")
def summary(request: SummaryRequest) -> SummaryResponse:
    """Bilan pour les secours, construit sans modèle de langage."""
    result = chat_service.summary(request.session_id, request.language)
    if result is None:
        raise HTTPException(404, "Session inconnue.")
    return result


@app.post("/transcribe")
async def transcribe(request: Request, language: Language = "fr") -> TranscribeResponse:
    """Transcrit un enregistrement. Le texte doit ensuite être envoyé à /chat comme un message."""
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO:
            raise HTTPException(413, "Enregistrement trop long.")
    if not audio:
        raise HTTPException(422, "Enregistrement vide.")
    try:
        text = await run_in_threadpool(voice.transcribe, bytes(audio), language)
    except Exception as error:
        if isinstance(error, HTTPError) and error.code == 422:
            raise HTTPException(422, "Enregistrement illisible.") from None
        logger.error("Transcription indisponible : %s", type(error).__name__)
        raise HTTPException(503, "Voix indisponible.") from None
    return TranscribeResponse(text=text)


@app.post("/speak")
def speak(request: SpeakRequest) -> Response:
    """Lit la dernière réponse de la session. Un texte libre n'est jamais accepté."""
    spoken = chat_service.last_reply(request.session_id)
    if spoken is None:
        raise HTTPException(404, "Session inconnue.")
    try:
        audio = voice.speak(*spoken)
    except Exception as error:
        logger.error("Lecture à voix haute indisponible : %s", type(error).__name__)
        raise HTTPException(503, "Voix indisponible.") from None
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})
