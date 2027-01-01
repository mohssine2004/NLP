"""Arbre de décision fixe avec LangGraph.

    premier message -> alerte -> classer_scenario -> une branche par scénario -> afficher_etape
    scénario reconnu par le modèle -> confirmer_scenario : le témoin confirme avec un bouton
    message suivant -> classer_reponse -> afficher_etape, question_reponse ou fin
    renvoi vers une autre fiche -> changer_fiche -> afficher_etape ou fiche_indisponible

Le modèle de langage ne fournit qu'une étiquette. Le graphe choisit la suite et les textes
viennent d'une fiche validée ou de graph/texts.py.
"""

import logging
from datetime import UTC, datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from graph import texts
from graph.classifier import Classifier
from graph.sheets import Sheet, SheetStore, parse_link
from labels import BUTTONS, OTHER_SITUATION, OUT_OF_SCOPE, SCENARIOS, UNCERTAIN, button_text

logger = logging.getLogger(__name__)


class State(TypedDict, total=False):
    # Session, conservée entre deux messages.
    language: str
    alerted: bool
    scenario: str | None
    step_id: str | None
    sheets: dict[str, str]  # fiches déjà affichées : identifiant -> scénario
    # Pour le bilan (graph/summary.py) : début, dernière situation choisie et réponses données.
    started_at: str
    situation: dict[str, str] | None
    answers: list[dict[str, str]]
    # Message en cours, oublié ensuite.
    message: str | None
    choice_id: str | None
    label: str
    sheet_id: str | None  # fiche affichée par le témoin
    sheet: Sheet | None
    origin: Sheet | None  # fiche quittée par un renvoi
    reply: dict[str, Any]


SESSION_FIELDS = (
    "language", "alerted", "scenario", "step_id", "sheets", "started_at", "situation", "answers"
)
MAX_ANSWERS = 100


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _choices(ids, language: str) -> list[dict[str, str]]:
    return [{"id": id_, "label": button_text(id_, language)} for id_ in ids]


def _fixed(state: State, kind: str, text: dict[str, str], ids) -> dict[str, Any]:
    """Réponse avec un texte fixe, dans la langue de la session."""
    language = state["language"]
    return {
        "kind": kind,
        "language": language,
        "text": text[language],
        "choices": _choices(ids, language),
    }


def build_graph(store: SheetStore, classifier: Classifier):
    def read_label(state: State, allowed: list[str]) -> str:
        """Bouton choisi, sinon étiquette du modèle. Toute autre valeur devient `incertain`."""
        if state.get("choice_id"):
            label = state["choice_id"]
        else:
            # Le modèle ne peut pas passer une étape : les boutons ne lui sont pas proposés.
            allowed = [label for label in allowed if label not in BUTTONS]
            if not allowed:
                return UNCERTAIN
            try:
                label = classifier.classify(state["message"], allowed)
            except Exception as error:
                # Le message du témoin ne doit pas apparaître dans les journaux.
                logger.error("Classification indisponible : %s", type(error).__name__)
                return UNCERTAIN
        return label if label in allowed else UNCERTAIN

    def load_sheet(state: State) -> Sheet | None:
        """Fiche validée du scénario, en français si la langue demandée n'existe pas."""
        scenario = state["scenario"]
        try:
            for language in dict.fromkeys((state["language"], "fr")):
                sheet = store.get(scenario, language)
                if sheet and sheet.status == "validee" and sheet.scenario == scenario:
                    return sheet
        except Exception as error:
            logger.error("Fiches indisponibles : %s", type(error).__name__)
        return None

    # Nœuds

    def alert(state: State) -> State:
        return {"alerted": True, "started_at": _now(), "reply": {"alert": texts.ALERT[state["language"]]}}

    def classify_scenario(state: State) -> State:
        return {"label": read_label(state, [*SCENARIOS, OUT_OF_SCOPE])}

    def ask_scenario(state: State) -> State:
        reply = _fixed(state, "question", texts.ASK_SCENARIO, SCENARIOS)
        update = {"scenario": None, "step_id": None, "reply": state.get("reply", {}) | reply}
        if state.get("choice_id") == OTHER_SITUATION:
            update["situation"] = None
        return update

    def confirm_scenario(state: State) -> State:
        """Le modèle peut se tromper : seul un bouton lance un scénario."""
        label = state["label"]
        reply = _fixed(state, "question", texts.CONFIRM_SCENARIO, [label, OTHER_SITUATION])
        reply["text"] = reply["text"].format(scenario=button_text(label, state["language"]))
        return {"scenario": None, "step_id": None, "reply": state.get("reply", {}) | reply}

    def out_of_scope(state: State) -> State:
        reply = _fixed(state, "out_of_scope", texts.OUT_OF_SCOPE, SCENARIOS)
        return {"reply": state.get("reply", {}) | reply}

    def start_scenario(scenario: str):
        def node(state: State) -> State:
            sheet = load_sheet(state | {"scenario": scenario})
            step_id = sheet.steps[0].id if sheet else None
            situation = {"id": scenario, "time": _now()}
            return {"scenario": scenario, "sheet": sheet, "step_id": step_id, "situation": situation}

        return node

    def classify_answer(state: State) -> State:
        sheet = load_sheet(state)
        step = sheet.step(state["step_id"]) if sheet else None
        if step is None or state.get("sheet_id") not in (None, sheet.id):
            return {"sheet": None, "label": UNCERTAIN}
        label = read_label(state, [*step.next, OTHER_SITUATION])
        if label not in step.next:
            return {"sheet": sheet, "label": label}
        answer = {
            "scenario": sheet.scenario,
            "sheet_id": sheet.id,
            "sheet_version": sheet.version,
            "language": sheet.language,
            "step_id": step.id,
            "text": step.text,
            "question": step.question,
            "answer": label,
            "time": _now(),
        }
        answers = state.get("answers", [])
        last = answers[-1] if answers else {}
        if (last.get("sheet_id"), last.get("step_id")) == (sheet.id, step.id):
            # Même étape renvoyée : sa réponse est remplacée, pas ajoutée.
            answers = answers[:-1]
        return {
            "sheet": sheet,
            "label": label,
            "step_id": step.next[label],
            "answers": [*answers, answer][-MAX_ANSWERS:],
        }

    def change_sheet(state: State) -> State:
        """Suit un renvoi. La situation du bilan reste celle que le témoin a choisie."""
        scenario, step_id = parse_link(state["step_id"])
        sheet = load_sheet(state | {"scenario": scenario})
        step_id = step_id or (sheet.steps[0].id if sheet else None)
        if sheet and not sheet.step(step_id):
            logger.error("Renvoi vers une étape absente : %s/%s", scenario, step_id)
            sheet = None
        return {"scenario": scenario, "origin": state["sheet"], "sheet": sheet, "step_id": step_id}

    def show_step(state: State) -> State:
        sheet = state["sheet"]
        step = sheet.step(state["step_id"])
        reply = {
            "kind": "instruction",
            "language": sheet.language,
            "text": step.text,
            "question": step.question,
            "source": {
                "sheet_id": sheet.id,
                "sheet_version": sheet.version,
                "step_id": step.id,
                "source": sheet.source,
            },
            "choices": _choices([*step.next, OTHER_SITUATION], sheet.language),
        }
        if "alert" in state.get("reply", {}):  # une réponse n'a qu'une langue : celle de la fiche
            reply["alert"] = texts.ALERT[sheet.language]
        return {"reply": reply, "sheets": state.get("sheets", {}) | {sheet.id: sheet.scenario}}

    def ask_answer(state: State) -> State:
        step = state["sheet"].step(state["step_id"])
        return {"reply": _fixed(state, "question", texts.ASK_ANSWER, [*step.next, OTHER_SITUATION])}

    def unavailable(state: State) -> State:
        reply = _fixed(state, "unavailable", texts.UNAVAILABLE, SCENARIOS)
        return {"scenario": None, "step_id": None, "reply": state.get("reply", {}) | reply}

    def finish(state: State) -> State:
        # Le scénario est gardé : si cette réponse se perd, le même choix redonne la fin.
        return {"step_id": None, "reply": _fixed(state, "end", texts.END, [OTHER_SITUATION])}

    # Transitions

    def from_start(state: State) -> str:
        if not state.get("alerted"):
            return "alerte"
        return "classer_reponse" if state.get("step_id") else "classer_scenario"

    def from_scenario_label(state: State) -> str:
        if state["label"] in SCENARIOS:
            return state["label"] if state.get("choice_id") else "confirmer_scenario"
        return "hors_perimetre" if state["label"] == OUT_OF_SCOPE else "question_scenario"

    def from_sheet(state: State) -> str:
        return "afficher_etape" if state["sheet"] else "fiche_indisponible"

    def from_answer_label(state: State) -> str:
        if state["sheet"] is None:
            return "fiche_indisponible"
        if state["label"] == OTHER_SITUATION:
            return "question_scenario"
        if state["label"] == UNCERTAIN:
            return "question_reponse"
        if parse_link(state["step_id"]):
            return "changer_fiche"
        return "afficher_etape" if state["step_id"] else "fin"

    graph = StateGraph(State)
    graph.add_node("alerte", alert)
    graph.add_node("classer_scenario", classify_scenario)
    graph.add_node("classer_reponse", classify_answer)
    for name, node in {
        "question_scenario": ask_scenario,
        "confirmer_scenario": confirm_scenario,
        "question_reponse": ask_answer,
        "hors_perimetre": out_of_scope,
        "fiche_indisponible": unavailable,
        "afficher_etape": show_step,
        "fin": finish,
    }.items():
        graph.add_node(name, node)
        graph.add_edge(name, END)
    for scenario in SCENARIOS:
        graph.add_node(scenario, start_scenario(scenario))
        graph.add_conditional_edges(scenario, from_sheet, ["afficher_etape", "fiche_indisponible"])

    graph.add_node("changer_fiche", change_sheet)
    graph.add_conditional_edges("changer_fiche", from_sheet, ["afficher_etape", "fiche_indisponible"])

    graph.add_conditional_edges(START, from_start, ["alerte", "classer_scenario", "classer_reponse"])
    graph.add_edge("alerte", "classer_scenario")
    graph.add_conditional_edges(
        "classer_scenario",
        from_scenario_label,
        [*SCENARIOS, "confirmer_scenario", "hors_perimetre", "question_scenario"],
    )
    graph.add_conditional_edges(
        "classer_reponse",
        from_answer_label,
        [
            "afficher_etape",
            "changer_fiche",
            "question_reponse",
            "question_scenario",
            "fiche_indisponible",
            "fin",
        ],
    )
    return graph.compile()
