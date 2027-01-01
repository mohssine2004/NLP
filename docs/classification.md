# Classification des messages

Le modèle choisit une étiquette de [`api/labels.py`](../api/labels.py) pour chaque message écrit. Il ne
rédige jamais de texte pour le témoin.

> **Résultat : 70 % sur le scénario, pour une cible de 95 %.** La darija en lettres latines n'atteint
> que 29 %. Ces taux sont mesurés avec une confiance minimale de 0,7. Avec la valeur actuelle de 0,9, le
> taux est de 67 % (102/152), avec moins d'erreurs graves. L'équipe doit décider si ce modèle peut être
> utilisé, et à quelles conditions.

## Fonctionnement

1. `api/classification/` envoie le message à `qwen2.5:3b` dans Ollama, avec une température de 0 et une
   sortie limitée aux étiquettes possibles et à `incertain`.
2. La réponse est vérifiée avec Pydantic. Une sortie invalide devient `incertain`.
3. Si la confiance est inférieure à 0,9, l'étiquette devient `incertain` et le témoin voit les boutons.
   La confiance est la probabilité donnée par le modèle à son étiquette. Elle n'est pas une garantie :
   le modèle se trompe parfois avec une confiance élevée.
4. Un scénario reconnu n'est jamais lancé directement : l'application demande au témoin de le
   confirmer avec un bouton. Une réponse écrite à une question, elle, n'est pas confirmée.
5. Si Ollama est arrêté, sans modèle ou ne répond pas en 6 s, l'API continue avec les boutons.
6. Au démarrage, l'API charge le modèle en arrière-plan et le garde en mémoire (2,2 Go). Elle le
   recharge si Ollama redémarre. Pendant ce chargement (30 à 40 s
   mesurées sur une machine occupée), les messages donnent les boutons.

Le message du témoin est transmis comme une donnée JSON. Même s'il contient des ordres, la sortie
reste une étiquette de la liste ; une mauvaise étiquette reste possible.

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `CLASSIFIER_MODEL` | `qwen2.5:3b` | Modèle Ollama |
| `CLASSIFIER_TIMEOUT` | `6` | Délai maximal en secondes, inférieur à 10 |
| `CLASSIFIER_MIN_CONFIDENCE` | `0.9` | Confiance minimale, de 0 à 1 |

## Mesure

Mesure du 1er janvier 2027 avec les 220 messages relus de T04, sur le CPU de la machine décrite dans
[`modeles.md`](modeles.md). Les tableaux par langue et par étiquette utilisent une confiance minimale
de 0,7, et ont été mesurés avant l'ajout de la confirmation.

Le prompt a été réglé avec d'autres messages, rédigés par une IA (`tests/data/reglage.jsonl`), puis figé
avant la mesure. Un test vérifie qu'aucun message de T04 ne s'y trouve mot pour mot. Les formules très
courtes se ressemblent forcément.

Une **erreur grave** est une mauvaise étiquette qui fait avancer le témoin : un mauvais scénario ou une
mauvaise réponse, au lieu d'une question avec des boutons.

### Scénario (premier message)

| Langue | Justes | Taux | Erreurs graves |
| --- | --- | --- | --- |
| Ensemble | 107/152 | 70 % | 11 |
| Français | 35/38 | 92 % | 2 |
| Arabe | 32/38 | 84 % | 1 |
| Darija, lettres arabes | 29/38 | 76 % | 1 |
| Darija, lettres latines | 11/38 | 29 % | 7 |

| Étiquette attendue | Justes | Taux | Erreurs graves |
| --- | --- | --- | --- |
| `arret_cardiaque` | 11/20 | 55 % | 5 |
| `etouffement` | 15/20 | 75 % | 0 |
| `hemorragie` | 15/20 | 75 % | 1 |
| `brulure` | 15/20 | 75 % | 1 |
| `inconscience` | 16/20 | 80 % | 1 |
| `avc` | 12/20 | 60 % | 1 |
| `incertain` | 11/16 | 69 % | 1 |
| `hors_perimetre` | 12/16 | 75 % | 1 |

Confusions graves : `arret_cardiaque` classé `inconscience` (5 fois), puis une fois chacune
`hemorragie` → `arret_cardiaque`, `brulure` → `etouffement`, `inconscience` → `avc`,
`avc` → `inconscience`, `incertain` → `arret_cardiaque` et `hors_perimetre` → `brulure`.

Les 34 autres erreurs mènent aux boutons : 28 `incertain` et 6 `hors_perimetre`.

### Réponse à une question

Les cinq réponses sont proposées à chaque fois. Dans l'application, une étape en propose souvent moins.

| Langue | Justes | Taux | Erreurs graves |
| --- | --- | --- | --- |
| Ensemble | 55/68 | 81 % | 5 |
| Français | 16/17 | 94 % | 0 |
| Arabe | 16/17 | 94 % | 0 |
| Darija, lettres arabes | 14/17 | 82 % | 2 |
| Darija, lettres latines | 9/17 | 53 % | 3 |

| Étiquette attendue | Justes | Taux | Erreurs graves |
| --- | --- | --- | --- |
| `oui` | 10/12 | 83 % | 0 |
| `non` | 7/12 | 58 % | 1 |
| `respire` | 11/12 | 92 % | 0 |
| `ne_respire_pas` | 11/12 | 92 % | 1 |
| `saigne` | 9/12 | 75 % | 2 |
| `incertain` | 7/8 | 88 % | 1 |

Confusions graves : `saigne` → `ne_respire_pas` (2 fois), puis une fois chacune
`non` → `ne_respire_pas`, `ne_respire_pas` → `respire` et `incertain` → `oui`.

### Effet de la confiance minimale

| Confiance minimale | Scénarios justes | Erreurs graves | Réponses justes | Erreurs graves |
| --- | --- | --- | --- | --- |
| 0 | 112/152 | 26 | 56/68 | 10 |
| 0,7 | 107/152 | 11 | 55/68 | 5 |
| **0,9 (actuelle)** | 102/152 | 4 | 52/68 | 2 |
| 0,99 | 86/152 | 2 | 47/68 | 1 |

La valeur 0,7 a été fixée avant la mesure. La valeur 0,9 a été choisie d'après ce tableau : elle reste à
vérifier avec de nouveaux messages.

### Temps de réponse

Médiane 1,37 s, 95 % des appels sous 2,50 s, maximum 3,12 s, avec d'autres programmes actifs. Aucun
appel n'a dépassé 6 s, modèle déjà chargé.

## Refaire la mesure

Avec le modèle installé. Compter 5 à 10 minutes et laisser la machine au repos.

```bash
docker compose up -d ollama
docker compose build api
docker compose run --rm --no-deps -e PYTHONPATH=/app -v ./tests:/tests api python /tests/evaluer_classification.py
```

## Améliorations possibles

- Pour la darija en lettres latines, proposer directement les boutons, ou convertir le texte en lettres
  arabes avant la classification.
- Essayer un modèle plus grand sur une machine avec un GPU.

Ne jamais modifier les messages de test ni les copier dans le prompt pour améliorer le score.
