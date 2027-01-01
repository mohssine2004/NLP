"""Tests de l'ingestion des fiches, avec un faux client Qdrant et du texte neutre."""

from types import SimpleNamespace

import pytest

from graph.classifier import NoClassifier
from graph.service import ChatService
from ingestion.fiches import charger_fiches, fiche_vers_sheet, lire_fiche
from ingestion.qdrant_store import (
    COLLECTION,
    QdrantSheetStore,
    ingest,
    synchroniser,
)
from schemas import ChatRequest

FICHE = """\
identifiant: test_{scenario}
scenario: {scenario}
source: source de test
version: "0.1"
langue: {langue}
statut_validation: {statut}
validateur: validateur de test
etapes:
  - identifiant: etape_1
    texte: "texte de test 1"
    question: "question de test ?"
    reponses:
      oui: etape_2
      non: etape_3
      suite: null
  - identifiant: etape_2
    texte: "texte de test 2"
    reponses:
      suite: null
  - identifiant: etape_3
    texte: "texte de test 3"
    reponses:
      suite: null
"""


def ecrire_fiche(dossier, scenario="avc", langue="fr", statut="validee", etapes=None, nom=None):
    texte = FICHE.format(scenario=scenario, langue=langue, statut=statut)
    if etapes is not None:
        tete, _, _ = texte.partition("etapes:")
        texte = tete + "etapes: []\n"
    nom = nom or f"{scenario}_{langue}"
    (dossier / f"{nom}.yaml").write_text(texte, encoding="utf-8")
    return dossier / f"{nom}.yaml"


class FauxEmbedder:
    """Embedding factice : la taille du vecteur n'a pas d'importance ici."""

    def embed(self, texts):
        return [[float(len(texte))] * 4 for texte in texts]


class FauxQdrant:
    """Remplace QdrantClient : mêmes méthodes, stockage en mémoire."""

    def __init__(self):
        self.collections = {}
        self.points = {}

    def collection_exists(self, name):
        return name in self.collections

    def create_collection(self, name, vectors_config):
        self.collections[name] = vectors_config

    def get_collection(self, name):
        size = self.collections[name].size
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(vectors=SimpleNamespace(size=size))
            )
        )

    def upsert(self, collection_name, points):
        for point in points:
            self.points[point.id] = point

    def scroll(self, collection_name, scroll_filter=None, limit=100, offset=None,
               with_payload=None, with_vectors=None):
        conditions = (scroll_filter.must if scroll_filter else []) or []
        trouves = [
            SimpleNamespace(id=point_id, payload=point.payload)
            for point_id, point in self.points.items()
            if all(point.payload.get(c.key) == c.match.value for c in conditions)
        ][:limit]
        return trouves, None

    def delete(self, collection_name, points_selector):
        for point_id in points_selector.points:
            self.points.pop(point_id, None)


@pytest.fixture
def qdrant():
    return FauxQdrant()


def stocker(dossier, qdrant):
    fiches = charger_fiches(dossier)
    return ingest(fiches, client=qdrant, embedder=FauxEmbedder())


def test_lecture_fiche_avec_etapes_imbriquees(tmp_path):
    chemin = ecrire_fiche(tmp_path)

    fiche = lire_fiche(chemin)
    assert fiche["identifiant"] == "test_avc"
    chargees = charger_fiches(tmp_path)

    assert len(chargees) == 1
    sheet = chargees[0].sheet
    assert sheet.id == "test_avc" and sheet.status == "validee"
    assert [step.id for step in sheet.steps] == ["etape_1", "etape_2", "etape_3"]
    assert sheet.steps[0].text == "texte de test 1"
    assert sheet.steps[0].next == {"oui": "etape_2", "non": "etape_3", "suite": None}
    assert chargees[0].validateur == "validateur de test"


def test_fiche_sans_etapes_ignoree(tmp_path, capsys):
    ecrire_fiche(tmp_path, etapes=[])

    assert charger_fiches(tmp_path) == []
    assert "aucune étape" in capsys.readouterr().out


def test_version_non_quotée_refusee(tmp_path):
    chemin = ecrire_fiche(tmp_path)
    texte = chemin.read_text(encoding="utf-8").replace('version: "0.1"', "version: 0.1")
    chemin.write_text(texte, encoding="utf-8")

    with pytest.raises(ValueError, match="version"):
        fiche_vers_sheet(lire_fiche(chemin), chemin.name)


def test_reponse_inconnue_refusee(tmp_path):
    chemin = ecrire_fiche(tmp_path)
    texte = chemin.read_text(encoding="utf-8").replace("      oui: etape_2", "      peutetre: etape_2")
    chemin.write_text(texte, encoding="utf-8")

    with pytest.raises(ValueError, match="réponse inconnue"):
        fiche_vers_sheet(lire_fiche(chemin), chemin.name)


def test_ingestion_deux_fois_sans_doublon(tmp_path, qdrant):
    ecrire_fiche(tmp_path)

    stocker(tmp_path, qdrant)
    premier = dict(qdrant.points)
    stocker(tmp_path, qdrant)

    assert len(qdrant.points) == len(premier) == 3
    assert all(qdrant.points[pid].payload["text"].startswith("texte de test") for pid in qdrant.points)


def test_etapes_obsoletes_supprimees(tmp_path, qdrant):
    chemin = ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)
    assert len(qdrant.points) == 3

    # La fiche ne contient plus que la première étape, qui mène directement à la fin.
    chemin.write_text(
        'identifiant: test_avc\nscenario: avc\nsource: source de test\nversion: "0.1"\n'
        'langue: fr\nstatut_validation: validee\nvalidateur: validateur de test\n'
        'etapes:\n  - identifiant: etape_1\n    texte: "texte de test 1"\n'
        '    reponses:\n      suite: null\n',
        encoding="utf-8",
    )
    stocker(tmp_path, qdrant)

    assert len(qdrant.points) == 1
    store = QdrantSheetStore(client=qdrant)
    assert [step.id for step in store.get("avc", "fr").steps] == ["etape_1"]


def test_store_renvoie_la_bonne_fiche(tmp_path, qdrant):
    ecrire_fiche(tmp_path, scenario="avc", langue="fr")
    ecrire_fiche(tmp_path, scenario="brulure", langue="ary", nom="brulure_ary")
    stocker(tmp_path, qdrant)

    store = QdrantSheetStore(client=qdrant)
    assert store.get("avc", "fr").id == "test_avc"
    assert store.get("brulure", "ary").language == "ary"
    assert store.get("avc", "ary") is None
    assert store.get("inconscience", "fr") is None


def test_texte_conserve_a_l_identique(tmp_path, qdrant):
    ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)

    sheet = QdrantSheetStore(client=qdrant).get("avc", "fr")
    assert [step.text for step in sheet.steps] == ["texte de test 1", "texte de test 2", "texte de test 3"]
    assert sheet.steps[0].next["non"] == "etape_3"


def test_fiche_non_validee_jamais_affichee(tmp_path, qdrant):
    ecrire_fiche(tmp_path, statut="non_validee")
    stocker(tmp_path, qdrant)

    store = QdrantSheetStore(client=qdrant)
    assert store.get("avc", "fr").status == "non_validee"

    chat = ChatService(store=store, classifier=NoClassifier())
    reponse = chat.reply(ChatRequest(choice_id="avc"))
    assert reponse.kind == "unavailable"


def test_fiche_validee_affichee_depuis_qdrant(tmp_path, qdrant):
    ecrire_fiche(tmp_path, statut="validee")
    stocker(tmp_path, qdrant)

    chat = ChatService(store=QdrantSheetStore(client=qdrant), classifier=NoClassifier())
    reponse = chat.reply(ChatRequest(choice_id="avc"))

    assert reponse.kind == "instruction"
    assert reponse.text == "texte de test 1"
    assert reponse.source.sheet_id == "test_avc"


def test_qdrant_indisponible_leve_une_erreur_rapide():
    store = QdrantSheetStore(url="http://127.0.0.1:9", timeout=0.5)

    with pytest.raises(Exception):
        store.get("avc", "fr")


def chat_depuis_qdrant(qdrant):
    return ChatService(store=QdrantSheetStore(client=qdrant), classifier=NoClassifier())


def test_fiche_supprimee_disparait_de_qdrant(tmp_path, qdrant):
    chemin = ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)
    assert chat_depuis_qdrant(qdrant).reply(ChatRequest(choice_id="avc")).kind == "instruction"

    chemin.unlink()
    stats = synchroniser(tmp_path, qdrant, FauxEmbedder())

    assert stats["fiches_retirees"] == ["test_avc"]
    assert len(qdrant.points) == 0
    assert QdrantSheetStore(client=qdrant).get("avc", "fr") is None
    assert chat_depuis_qdrant(qdrant).reply(ChatRequest(choice_id="avc")).kind == "unavailable"


def test_fiche_vidée_disparait_de_qdrant(tmp_path, qdrant):
    chemin = ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)

    chemin.write_text(
        'identifiant: test_avc\nscenario: avc\nsource: source de test\nversion: "0.1"\n'
        'langue: fr\nstatut_validation: validee\nvalidateur: validateur de test\n'
        'etapes: []\n',
        encoding="utf-8",
    )
    stats = synchroniser(tmp_path, qdrant, FauxEmbedder())

    assert stats["fiches_retirees"] == ["test_avc"]
    assert QdrantSheetStore(client=qdrant).get("avc", "fr") is None
    assert chat_depuis_qdrant(qdrant).reply(ChatRequest(choice_id="avc")).kind == "unavailable"


def test_identifiant_change_supprime_l_ancienne_fiche(tmp_path, qdrant):
    chemin = ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)

    # Nouveau contenu et nouvel identifiant : l'ancien ne doit plus être affiché.
    chemin.unlink()
    ecrire_fiche(tmp_path, nom="test_avc2")
    chemin2 = tmp_path / "test_avc2.yaml"
    chemin2.write_text(
        chemin2.read_text(encoding="utf-8").replace("identifiant: test_avc", "identifiant: test_avc2")
        .replace("texte de test 1", "texte de test nouveau"),
        encoding="utf-8",
    )
    stats = synchroniser(tmp_path, qdrant, FauxEmbedder())

    assert stats["fiches_retirees"] == ["test_avc"]
    sheet = QdrantSheetStore(client=qdrant).get("avc", "fr")
    assert sheet.id == "test_avc2"
    assert sheet.steps[0].text == "texte de test nouveau"


def test_dossier_introuvable_ne_supprime_rien(tmp_path, qdrant):
    chemin = ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)
    avant = dict(qdrant.points)

    with pytest.raises(FileNotFoundError):
        synchroniser(tmp_path / "absent", qdrant, FauxEmbedder())

    assert qdrant.points == avant


def test_fiche_invalide_ne_supprime_rien(tmp_path, qdrant):
    ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)
    avant = dict(qdrant.points)

    (tmp_path / "avc_fr_casse.yaml").write_text(
        "identifiant: casse\nscenario: avc\n", encoding="utf-8"
    )
    with pytest.raises(ValueError):
        synchroniser(tmp_path, qdrant, FauxEmbedder())

    assert qdrant.points == avant


def test_synchroniser_sans_fiche_vide_la_collection(tmp_path, qdrant):
    ecrire_fiche(tmp_path)
    stocker(tmp_path, qdrant)
    chemin = next(tmp_path.glob("*.yaml"))
    chemin.unlink()

    stats = synchroniser(tmp_path, qdrant)  # pas d'embedder : Ollama ne doit pas être appelé

    assert stats == {"fiches": 0, "etapes": 0, "fiches_retirees": ["test_avc"]}
    assert qdrant.points == {}


def test_collection_absente_ne_plante_pas(tmp_path, qdrant):
    stats = synchroniser(tmp_path, qdrant)

    assert stats["fiches_retirees"] == []
    assert COLLECTION not in qdrant.collections
