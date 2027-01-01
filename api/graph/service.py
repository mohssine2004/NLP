"""Relie la route de conversation au graphe et garde les sessions en mémoire."""

import time
from collections import OrderedDict
from threading import Lock
from uuid import UUID, uuid4

from graph.classifier import Classifier
from graph.sheets import SheetStore
from graph.tree import SESSION_FIELDS, State, build_graph
from schemas import ChatRequest, ChatResponse, EmergencyNumber

EMERGENCY_NUMBERS = [
    EmergencyNumber(number="141", service="SAMU"),
    EmergencyNumber(number="15", service="Protection civile"),
]


class ChatService:
    """Les sessions restent en mémoire, sans le texte des messages, et expirent."""

    def __init__(
        self,
        store: SheetStore,
        classifier: Classifier,
        max_sessions: int = 1000,
        ttl_seconds: float = 7200,
    ):
        self._graph = build_graph(store, classifier)
        self._sessions: OrderedDict[UUID, tuple[float, State]] = OrderedDict()
        self._lock = Lock()
        self._max_sessions = max_sessions
        self._ttl = ttl_seconds

    def reply(self, request: ChatRequest) -> ChatResponse:
        session_id, session = self._load(request.session_id)
        if request.language:
            session["language"] = request.language
        # La réponse porte sur l'étape que le témoin a sous les yeux. Si une réponse du serveur
        # s'est perdue, renvoyer le même choix redonne donc la même étape, sans en sauter.
        session["step_id"] = request.step_id if session.get("scenario") else None

        result = self._graph.invoke(
            session | {"message": request.message, "choice_id": request.choice_id}
        )

        self._save(session_id, {key: result[key] for key in SESSION_FIELDS if key in result})
        # Les textes fixes n'existent qu'en français pour le moment.
        reply = {"language": "fr"} | result["reply"]
        return ChatResponse(session_id=session_id, emergency_numbers=EMERGENCY_NUMBERS, **reply)

    def _load(self, session_id: UUID | None) -> tuple[UUID, State]:
        """Une session absente, inconnue ou expirée repart du début, avec l'alerte."""
        with self._lock:
            saved = self._sessions.get(session_id)
            if saved and time.monotonic() - saved[0] < self._ttl:
                return session_id, dict(saved[1])
        return uuid4(), {"language": "fr"}

    def _save(self, session_id: UUID, session: State) -> None:
        now = time.monotonic()
        with self._lock:
            self._sessions[session_id] = (now, session)
            self._sessions.move_to_end(session_id)
            while self._sessions:
                oldest = next(iter(self._sessions.values()))
                if len(self._sessions) <= self._max_sessions and now - oldest[0] < self._ttl:
                    break
                self._sessions.popitem(last=False)
