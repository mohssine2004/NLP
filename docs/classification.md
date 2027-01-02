# Classification des messages

L'application choisit une étiquette de [`api/labels.py`](../api/labels.py) pour chaque message écrit. Aucun
modèle ne rédige de texte pour le témoin.

> **Résultat : 82 % sur la situation, pour une cible de 95 %, et 93 % sur les réponses.** La darija en
> lettres latines reste le point faible (58 % sur la situation). La cible n'est pas atteinte : les boutons et
> la confirmation de la situation restent donc nécessaires.

## Fonctionnement

1. **Modèle de langage :** `qwen2.5:3b` dans Ollama, température 0, sortie limitée aux étiquettes possibles
   et vérifiée avec Pydantic.
2. **Similarité :** `bge-m3` transforme le message en vecteur, puis une régression logistique donne une
   probabilité à chaque étiquette. Elle est entraînée sur `api/classification/exemples.py`.
3. **Combinaison :** moyenne des deux avis (30 % et 70 %). Sous 0,5 pour une situation ou 0,6 pour une
   réponse, l'étiquette devient `incertain` et le témoin voit les boutons.
4. Une situation reconnue n'est jamais lancée directement : le témoin la confirme avec un bouton. Une
   réponse écrite n'est pas confirmée, d'où un seuil plus strict.
5. Si un des deux avis manque, l'autre doit atteindre 0,9. Si les deux manquent, l'API continue avec les
   boutons. Le modèle de langage a 6 s pour répondre, et la similarité 2 s.
6. Au démarrage, les modèles sont chargés en arrière-plan et gardés en mémoire (2,2 Go et 1,2 Go). Sur un
   PC lent, cela peut prendre 2 à 3 minutes, pendant lesquelles les messages donnent les boutons.

Le message du témoin est transmis comme une donnée JSON. Même s'il contient des ordres, la sortie
reste une étiquette de la liste ; une mauvaise étiquette reste possible.

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `CLASSIFIER_MODEL` | `qwen2.5:3b` | Modèle Ollama |
| `CLASSIFIER_TIMEOUT` | `6` | Délai maximal en secondes, inférieur à 10 |
| `CLASSIFIER_MIN_CONFIDENCE` | `0.5` | Confiance minimale pour une situation |
| `CLASSIFIER_MIN_ANSWER_CONFIDENCE` | `0.6` | Confiance minimale pour une réponse |

## Mesure

Mesure du 2 janvier 2027 avec les 220 messages relus de T04, sur un Intel i5-8365U sans GPU. Les réglages ont
été fixés avant, avec `tests/data/reglage.jsonl` et une validation croisée sur les exemples. Un test vérifie
qu'aucun message de T04 ne se trouve dans les exemples.

Une **erreur grave** est une mauvaise étiquette au lieu d'une question avec des boutons.

| | Avant (modèle seul, seuil 0,9) | Maintenant |
| --- | --- | --- |
| Situation, justes | 102/152 (67 %) | **124/152 (82 %)** |
| Situation, erreurs graves (confirmées par un bouton) | 4 | 8 |
| Réponse, justes | 52/68 (76 %) | **63/68 (93 %)** |
| Réponse, erreurs graves (non confirmées) | 2 | **0** |

| Langue | Situation | Erreurs graves | Réponse | Erreurs graves |
| --- | --- | --- | --- | --- |
| Français | 34/38 (89 %) | 0 | 15/17 (88 %) | 0 |
| Arabe | 35/38 (92 %) | 2 | 17/17 (100 %) | 0 |
| Darija, lettres arabes | 33/38 (87 %) | 1 | 15/17 (88 %) | 0 |
| Darija, lettres latines | 22/38 (58 %) | 5 | 16/17 (94 %) | 0 |

| Situation attendue | Justes | Erreurs graves |
| --- | --- | --- |
| `arret_cardiaque` | 10/20 (50 %) | 3 |
| `etouffement` | 15/20 (75 %) | 3 |
| `hemorragie` | 17/20 (85 %) | 0 |
| `brulure` | 14/20 (70 %) | 2 |
| `inconscience` | 18/20 (90 %) | 0 |
| `avc` | 20/20 (100 %) | 0 |
| `incertain` | 16/16 (100 %) | 0 |
| `hors_perimetre` | 14/16 (88 %) | 0 |

Confusions graves : `arret_cardiaque` → `inconscience` (3), `etouffement` → `avc` (2), `brulure` →
`etouffement` (2) et `etouffement` → `brulure` (1). La fiche « inconscience » vérifie la respiration et renvoie
vers l'arrêt cardiaque, ce qui limite la première.

Temps : médiane 2,5 s, 95 % sous 3,9 s, maximum 8,6 s. Deux messages sur 220 ont dépassé 6 s.

Les exemples en arabe et en darija ont été rédigés par une IA : ils restent à relire.

## Refaire la mesure

Avec le modèle installé. Compter environ 10 minutes et laisser la machine au repos.

```bash
docker compose up -d ollama
docker compose build api
docker compose run --rm --no-deps -e PYTHONPATH=/app -v ./tests:/tests api python /tests/evaluer_classification.py
```

Après un changement de `exemples.py`, recalculer les poids :

```bash
docker compose run --rm -v ./api:/app api python -m classification.similarite
```

## Améliorations possibles

- Ajouter des exemples écrits par de vraies personnes, surtout en darija en lettres latines et pour l'arrêt
  cardiaque.
- Essayer un modèle plus grand sur une machine avec un GPU.

Ne jamais copier les messages de test dans les exemples ou dans le prompt pour améliorer le score.
