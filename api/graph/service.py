"""Relie la route de conversation au graphe et garde les sessions en mémoire."""

import time
from collections import OrderedDict
from threading import Lock
from uuid import UUID, uuid4

from graph.classifier import Classifier
from graph.sheets import SheetStore
from graph.summary import build_summary
from graph.tree import SESSION_FIELDS, State, build_graph
from guardrails import journal
from schemas import ChatRequest, ChatResponse, EmergencyNumber, Language, SummaryResponse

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
        self._sessions: OrderedDict[UUID, tuple[float, State, tuple[str, str]]] = OrderedDict()
        self._lock = Lock()
        self._max_sessions = max_sessions
        self._ttl = ttl_seconds

    def reply(self, request: ChatRequest) -> ChatResponse:
        session_id, session = self._load(request.session_id)
        if request.language:
            session["language"] = request.language
        # La réponse porte sur l'étape que le témoin a sous les yeux. Si une réponse du serveur
        # s'est perdue, renvoyer le même choix redonne donc la même étape, sans en sauter.
        # Après un renvoi, la fiche affichée peut aussi être la précédente.
        session["scenario"] = session.get("sheets", {}).get(request.sheet_id, session.get("scenario"))
        session["step_id"] = request.step_id if session.get("scenario") else None

        result = self._graph.invoke(
            session
            | {
                "message": request.message,
                "choice_id": request.choice_id,
                "sheet_id": request.sheet_id,
            }
        )

        response = ChatResponse(
            session_id=session_id, emergency_numbers=EMERGENCY_NUMBERS, **result["reply"]
        )
        saved = {key: result[key] for key in SESSION_FIELDS if key in result}
        text = " ".join(filter(None, (response.alert, response.text, response.question)))
        self._save(session_id, saved, (text, response.language))
        journal.record(
            session_id,
            button=request.choice_id is not None,
            before=session["step_id"],
            state=result,
            kind=response.kind,
        )
        return response

    def last_reply(self, session_id: UUID) -> tuple[str, str] | None:
        """Texte affiché en dernier et sa langue : le seul texte que l'API peut lire à voix haute."""
        saved = self._find(session_id)
        return saved[2] if saved else None

    def summary(self, session_id: UUID, language: Language) -> SummaryResponse | None:
        saved = self._find(session_id)
        return build_summary(saved[1], language) if saved else None

    def _find(self, session_id: UUID) -> tuple[float, State, tuple[str, str]] | None:
        with self._lock:
            saved = self._sessions.get(session_id)
        return saved if saved and time.monotonic() - saved[0] < self._ttl else None

    def _load(self, session_id: UUID | None) -> tuple[UUID, State]:
        """Une session absente, inconnue ou expirée repart du début, avec l'alerte."""
        with self._lock:
            saved = self._sessions.get(session_id)
            if saved and time.monotonic() - saved[0] < self._ttl:
                return session_id, dict(saved[1])
        return uuid4(), {"language": "fr"}

    def _save(self, session_id: UUID, session: State, spoken: tuple[str, str]) -> None:
        now = time.monotonic()
        with self._lock:
            self._sessions[session_id] = (now, session, spoken)
            self._sessions.move_to_end(session_id)
            while self._sessions:
                oldest = next(iter(self._sessions.values()))
                if len(self._sessions) <= self._max_sessions and now - oldest[0] < self._ttl:
                    break
                self._sessions.popitem(last=False)
