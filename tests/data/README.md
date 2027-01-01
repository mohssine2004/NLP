# Messages de test

`messages.jsonl` sert à mesurer la classification (T10). Une ligne JSON par message :

```json
{"texte": "...", "langue": "fr", "ecriture": "latine", "etape": "scenario", "etiquette": "brulure", "relu": false}
```

| Champ | Valeurs |
| --- | --- |
| `texte` | Ce que le témoin écrit, fautes comprises |
| `langue` | `fr`, `ar` ou `ary` (darija marocaine) |
| `ecriture` | `latine` ou `arabe` |
| `etape` | `scenario` (premier message) ou `reponse` (réponse à une question) |
| `etiquette` | Étiquette attendue, définie dans `api/labels.py` |
| `relu` | `true` seulement si un membre de l'équipe a relu le message |

Chaque situation est écrite dans les quatre cas (français, arabe, darija en lettres arabes, darija en
lettres latines), pour comparer les langues entre elles.

## Choix des étiquettes

- `arret_cardiaque` : la personne ne respire pas, ou pas vraiment.
- `inconscience` : elle ne réagit pas, mais le message dit qu'elle respire.
- `incertain` : le message ne suffit pas pour choisir, par exemple « Il ne me répond pas » sans rien
  sur la respiration.
- `hors_perimetre` : aucun lien avec les six scénarios, même si c'est un problème de santé.

## Règles

- Décrire seulement ce que le témoin voit ou dit : aucun conseil, aucun geste.
- Aucune donnée personnelle réelle.
- Ne pas copier ces messages dans le prompt du modèle, et ne pas les modifier pour améliorer le score.
- `tests/test_messages.py` vérifie le format, les doublons et la couverture.
