"""Stockage des fiches dans Qdrant et lecture exacte par scénario et langue.

Un point par étape : le vecteur (bge-m3) servira à la recherche hybride prévue
au sprint 2, et la lecture du graphe se fait par filtre exact sur les
métadonnées, jamais par similarité. Le texte est conservé tel quel.
"""

import json
import logging
import uuid
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models

from graph.sheets import Sheet, Step
from ingestion.fiches import FicheChargee, charger_fiches

logger = logging.getLogger(__name__)

COLLECTION = "protocoles"
# bge-m3 produit des vecteurs de 1024 dimensions.
EMBEDDING_SIZE = 1024
# Identifiants de points stables : une ré-ingestion écrase au lieu de dupliquer.
_POINT_NAMESPACE = uuid.UUID("3f6c2a52-6a1e-4c3b-9f7e-2d6b1c0a9e05")


def _point_id(sheet_id: str, step_id: str) -> str:
    return str(uuid.uuid5(_POINT_NAMESPACE, f"{sheet_id}/{step_id}"))


def _filtre(**conditions: str) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(key=cle, match=models.MatchValue(value=valeur))
            for cle, valeur in conditions.items()
        ]
    )


def ensure_collection(client: QdrantClient, name: str = COLLECTION) -> None:
    """Crée la collection si absente ; refuse une collection de taille différente."""
    if client.collection_exists(name):
        info = client.get_collection(name)
        taille = info.config.params.vectors.size
        if taille != EMBEDDING_SIZE:
            raise RuntimeError(
                f"La collection {name} a des vecteurs de {taille} dimensions, "
                f"attendu {EMBEDDING_SIZE} (bge-m3)."
            )
        return
    client.create_collection(
        name, vectors_config=models.VectorParams(size=EMBEDDING_SIZE, distance=models.Distance.COSINE)
    )


def _payload(sheet: Sheet, step: Step, position: int, validateur: str) -> dict[str, Any]:
    return {
        "sheet_id": sheet.id,
        "scenario": sheet.scenario,
        "language": sheet.language,
        "version": sheet.version,
        "source": sheet.source,
        "status": sheet.status,
        "validateur": validateur,
        "step_id": step.id,
        "position": position,
        # Le texte est stocké sans aucune modification.
        "text": step.text,
        "question": step.question,
        # JSON pour conserver les cibles null des fins de parcours.
        "next": json.dumps(step.next, ensure_ascii=False),
    }


def ingest(
    fiches: list[FicheChargee],
    client: QdrantClient,
    embedder: Any,
    collection: str = COLLECTION,
) -> dict[str, Any]:
    """Ingère les fiches : embeddings, points stables, fiches et étapes retirées.

    Tous les embeddings sont calculés avant la première écriture : si Ollama
    est en panne, rien n'est modifié dans Qdrant.
    """
    ensure_collection(client, collection)
    prepares = [
        (fiche, embedder.embed([step.text for step in fiche.sheet.steps]))
        for fiche in fiches
    ]
    total = 0
    for fiche, vectors in prepares:
        sheet = fiche.sheet
        points = [
            models.PointStruct(
                id=_point_id(sheet.id, step.id),
                vector=vector,
                payload=_payload(sheet, step, position, fiche.validateur),
            )
            for position, (step, vector) in enumerate(zip(sheet.steps, vectors))
        ]
        client.upsert(collection_name=collection, points=points)
        _supprimer_etapes_obsoletes(client, collection, sheet.id, {step.id for step in sheet.steps})
        total += len(points)
        print(f"{sheet.id} : {len(points)} étape(s) ingérée(s).")
    retirees = _supprimer_fiches_absentes(
        client, collection, {fiche.sheet.id for fiche in fiches}
    )
    return {"fiches": len(fiches), "etapes": total, "fiches_retirees": retirees}


def vider_collection(client: QdrantClient, collection: str = COLLECTION) -> list[str]:
    """Supprime toutes les fiches de la collection. Sans effet si elle n'existe pas."""
    if not client.collection_exists(collection):
        return []
    return _supprimer_fiches_absentes(client, collection, set())


def synchroniser(
    dossier: Path,
    client: QdrantClient,
    embedder: Any = None,
    collection: str = COLLECTION,
) -> dict[str, Any]:
    """Aligne Qdrant sur le contenu de data/protocoles/.

    Après l'appel, Qdrant ne contient que les fiches avec des étapes présentes
    dans le dossier : les fiches supprimées, vidées ou renommées disparaissent.
    En cas de fiche invalide ou de dossier introuvable, une erreur est levée
    avant tout contact avec Qdrant : rien n'est supprimé.
    """
    if not dossier.is_dir():
        raise FileNotFoundError(f"Dossier des fiches introuvable : {dossier}")
    fiches = charger_fiches(dossier)
    if fiches:
        if embedder is None:
            raise ValueError("Un embedder est requis pour ingérer des fiches.")
        return ingest(fiches, client, embedder, collection)
    return {
        "fiches": 0,
        "etapes": 0,
        "fiches_retirees": vider_collection(client, collection),
    }


def _supprimer_fiches_absentes(
    client: QdrantClient, collection: str, presentes: set[str]
) -> list[str]:
    """Supprime de Qdrant les fiches dont l'identifiant n'est plus dans `presentes`."""
    existants, _ = client.scroll(
        collection_name=collection,
        scroll_filter=None,
        limit=10000,
        with_payload=["sheet_id"],
        with_vectors=False,
    )
    par_fiche: dict[str, list[Any]] = {}
    for point in existants:
        par_fiche.setdefault(point.payload["sheet_id"], []).append(point.id)
    retirees = sorted(set(par_fiche) - presentes)
    for sheet_id in retirees:
        client.delete(
            collection_name=collection,
            points_selector=models.PointIdsList(points=par_fiche[sheet_id]),
        )
        print(f"{sheet_id} : retirée de Qdrant.")
    return retirees


def _supprimer_etapes_obsoletes(
    client: QdrantClient, collection: str, sheet_id: str, garder: set[str]
) -> None:
    """Retire de Qdrant les points d'une fiche dont l'étape n'existe plus."""
    existants, _ = client.scroll(
        collection_name=collection,
        scroll_filter=_filtre(sheet_id=sheet_id),
        limit=10000,
        with_payload=["step_id"],
        with_vectors=False,
    )
    obsolete = [
        point.id for point in existants if point.payload.get("step_id") not in garder
    ]
    if obsolete:
        client.delete(
            collection_name=collection,
            points_selector=models.PointIdsList(points=obsolete),
        )
        logger.info("%s : %d étape(s) obsolète(s) supprimée(s).", sheet_id, len(obsolete))


def _scroll_filtre(client: QdrantClient, collection: str, **conditions: str):
    return client.scroll(
        collection_name=collection,
        scroll_filter=_filtre(**conditions),
        limit=10000,
        with_payload=True,
        with_vectors=False,
    )[0]


class QdrantSheetStore:
    """SheetStore qui lit les fiches dans Qdrant par filtre exact.

    Ne se connecte pas à la construction : si Qdrant est en panne, l'API démarre
    quand même et le graphe répond « unavailable ».
    """

    def __init__(self, url: str | None = None, *, client: Any = None, timeout: float = 3.0):
        self._client = client if client is not None else QdrantClient(url=url, timeout=timeout)

    def get(self, scenario: str, language: str) -> Sheet | None:
        """Renvoie la fiche du scénario et de la langue, ou None."""
        points = _scroll_filtre(self._client, COLLECTION, scenario=scenario, language=language)
        groupes: dict[str, list[dict]] = {}
        for point in points:
            payload = point.payload
            groupes.setdefault(payload["sheet_id"], []).append(payload)
        if not groupes:
            return None
        if len(groupes) > 1:
            logger.warning(
                "Plusieurs fiches pour %s/%s : %s",
                scenario, language, sorted(groupes),
            )
        payloads = sorted(groupes.values(), key=lambda g: g[0]["sheet_id"])[0]
        payloads.sort(key=lambda p: p["position"])
        return Sheet(
            id=payloads[0]["sheet_id"],
            scenario=payloads[0]["scenario"],
            source=payloads[0]["source"],
            version=payloads[0]["version"],
            language=payloads[0]["language"],
            status=payloads[0]["status"],
            steps=[
                Step(
                    id=p["step_id"],
                    text=p["text"],
                    next=json.loads(p["next"]),
                    question=p.get("question"),
                )
                for p in payloads
            ],
        )
