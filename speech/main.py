"""Service vocal local : transcription avec Whisper et lecture à voix haute avec Piper.

Joignable seulement par l'API, sur le réseau Docker privé. L'audio reste en mémoire : il n'est ni
enregistré sur le disque, ni écrit dans les journaux.
"""

import io
import logging
import wave
from functools import lru_cache
from threading import Lock, Thread
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from modeles import VOICE_FILES, VOICES_DIR, WHISPER_DIR

logger = logging.getLogger("uvicorn.error")

Language = Literal["fr", "ar", "ary"]
MAX_AUDIO = 4 * 1024 * 1024

app = FastAPI(title="NLP voix", docs_url=None, redoc_url=None, openapi_url=None)

whisper_lock = Lock()
voice_lock = Lock()


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: Language


# Une erreur n'est pas mise en cache : le modèle est utilisable dès qu'il est téléchargé.
@lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel

    if not (WHISPER_DIR / "model.bin").is_file():
        raise FileNotFoundError("whisper")
    return WhisperModel(str(WHISPER_DIR), device="cpu", compute_type="int8", local_files_only=True)


@lru_cache(maxsize=4)
def voice(file: str):
    from piper import PiperVoice

    path = VOICES_DIR / file
    if not path.is_file():
        raise FileNotFoundError("voix")
    return PiperVoice.load(str(path))


def transcribe_audio(audio: bytes, language: str) -> str:
    import av
    from faster_whisper.audio import decode_audio

    with whisper_lock:
        model = whisper()
    try:
        samples = decode_audio(io.BytesIO(audio))
    except (av.FFmpegError, IndexError) as error:  # IndexError : fichier sans piste audio
        raise ValueError("Audio illisible") from error
    with whisper_lock:
        # Whisper n'a pas de code pour la darija : elle est traitée comme de l'arabe.
        segments, _ = model.transcribe(
            samples,
            language="fr" if language == "fr" else "ar",
            beam_size=1,
            vad_filter=True,  # sans parole, aucun texte n'est inventé
            condition_on_previous_text=False,
            without_timestamps=True,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()


@lru_cache(maxsize=64)
def read_aloud(text: str, language: str) -> bytes:
    """Les consignes sont fixes : leur audio est gardé en mémoire."""
    with voice_lock:
        speaker = voice(VOICE_FILES[language])
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as file:
            speaker.synthesize_wav(text, file)
    return buffer.getvalue()


def preload() -> None:
    voices = [(voice_lock, voice, (file,)) for file in sorted(set(VOICE_FILES.values()))]
    for lock, load, args in [(whisper_lock, whisper, ()), *voices]:
        try:
            with lock:
                load(*args)
        except Exception as error:
            logger.warning("Modèle vocal absent ou illisible : %s", type(error).__name__)


Thread(target=preload, daemon=True).start()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transcribe")
async def transcribe(request: Request, language: Language = "fr") -> dict[str, str]:
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO:
            raise HTTPException(413, "Audio trop long")
    try:
        return {"text": await run_in_threadpool(transcribe_audio, bytes(audio), language)}
    except ValueError:
        raise HTTPException(422, "Audio illisible") from None
    except FileNotFoundError:
        raise HTTPException(503, "Modèle absent") from None


@app.post("/speak")
def speak(speech: Speech) -> Response:
    try:
        return Response(read_aloud(speech.text, speech.language), media_type="audio/wav")
    except FileNotFoundError:
        raise HTTPException(503, "Modèle absent") from None
