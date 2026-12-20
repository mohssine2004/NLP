# Format des échanges entre la PWA et l'API

Proposition du ticket T02, à valider par l'équipe. Les modèles Pydantic sont dans
[`api/schemas.py`](../api/schemas.py).

La route de conversation n'existe pas encore : elle sera ajoutée par T09. Le chemin prévu est
`POST /api/chat`.

## Règle centrale

Le champ `text` de la réponse vient toujours d'une fiche validée ou d'un gabarit fixe. Il n'est
jamais rédigé par le modèle de langage, qui ne renvoie qu'une étiquette (T10).

## Requête

| Champ | Type | Obligatoire | Description |
| --- | --- | --- | --- |
| `session_id` | UUID | non | Absent au premier message, puis celui renvoyé par l'API |
| `message` | texte, 1 à 1000 caractères | l'un des deux | Ce que le témoin a écrit (ou dit, après transcription) |
| `choice_id` | texte, 1 à 64 caractères | l'un des deux | Identifiant du bouton choisi |
| `language` | `fr`, `ar` ou `ary` | non | `ary` est la darija marocaine |

Il faut envoyer soit `message`, soit `choice_id`, pas les deux. Tout autre champ est refusé.

```json
{
  "session_id": "3f8c2a52-6a1e-4c3b-9f7e-2d6b1c0a9e14",
  "message": "<message du témoin>",
  "language": "fr"
}
```

## Réponse

| Champ | Type | Description |
| --- | --- | --- |
| `session_id` | UUID | À renvoyer dans le message suivant |
| `kind` | `instruction`, `question`, `out_of_scope` ou `end` | Type de réponse |
| `language` | `fr`, `ar` ou `ary` | Langue du texte |
| `text` | texte | Texte à afficher et à lire, sans modification |
| `source` | objet ou `null` | Obligatoire quand `kind` vaut `instruction` |
| `choices` | liste | Boutons à afficher, éventuellement vide |
| `emergency_numbers` | liste | Toujours présente |

`source` contient `sheet_id`, `sheet_version`, `step_id` et `source`.

```json
{
  "session_id": "3f8c2a52-6a1e-4c3b-9f7e-2d6b1c0a9e14",
  "kind": "instruction",
  "language": "fr",
  "text": "<texte exact de l'étape, lu dans la fiche>",
  "source": {
    "sheet_id": "<identifiant de la fiche>",
    "sheet_version": "<version>",
    "step_id": "<identifiant de l'étape>",
    "source": "<référence de la source>"
  },
  "choices": [
    { "id": "<identifiant>", "label": "<libellé du bouton>" }
  ],
  "emergency_numbers": [
    { "number": "141", "service": "SAMU" },
    { "number": "15", "service": "Protection civile" }
  ]
}
```

## Points à valider par l'équipe

- La liste des étiquettes et des identifiants de boutons, avec Haron (T10).
- Le format des identifiants de fiche et d'étape, avec Hiba (T05 et T11).
- L'affichage de `choices` et de `emergency_numbers`, avec Soulaimane (T12).
- L'ajout du 112, une fois son libellé confirmé par une source officielle.
