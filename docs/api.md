# Format des échanges entre la PWA et l'API

Format à valider par l'équipe. Les modèles Pydantic sont dans
[`api/schemas.py`](../api/schemas.py).

La route est `POST /api/chat`.

- Un message libre est classé par un modèle local ([`classification.md`](classification.md)). Si le
  modèle est absent, trop lent ou pas assez sûr, la réponse est une question avec des boutons.
- Sans fiche validée, le choix d'un scénario renvoie `unavailable`.

Pour développer l'interface avec des fiches factices (textes « [FICTIF] », sans contenu médical),
mettre `FAKE_SHEETS=true` dans `.env`, puis relancer `docker compose up -d`.

## Règle centrale

Le champ `text` de la réponse vient toujours d'une fiche validée ou d'un gabarit fixe. Il n'est
jamais rédigé par le modèle de langage, qui ne renvoie qu'une étiquette (T10).

## Requête

| Champ | Type | Obligatoire | Description |
| --- | --- | --- | --- |
| `session_id` | UUID | non | Absent au premier message, puis celui renvoyé par l'API |
| `message` | texte, 1 à 1000 caractères | l'un des deux | Ce que le témoin a écrit (ou dit, après transcription) |
| `choice_id` | texte, 1 à 64 caractères | l'un des deux | Identifiant du bouton choisi |
| `step_id` | texte, 1 à 200 caractères | si une étape est affichée | `source.step_id` de l'étape affichée |
| `sheet_id` | texte, 1 à 200 caractères | avec `step_id` | `source.sheet_id` de l'étape affichée |
| `language` | `fr`, `ar` ou `ary` | non | `ary` est la darija marocaine |

L'API répond à partir de l'étape indiquée par `step_id`. Si une réponse s'est perdue, renvoyer la même
requête redonne donc la même étape, sans en sauter. Sans `step_id`, le message sert à choisir la situation.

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
| `kind` | `instruction`, `question`, `out_of_scope`, `unavailable` ou `end` | Type de réponse |
| `language` | `fr`, `ar` ou `ary` | Langue du texte |
| `alert` | texte ou `null` | Présent au premier message : à afficher avant tout le reste |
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
  "alert": null,
  "text": "<texte exact de l'étape, lu dans la fiche>",
  "question": "<question de la fiche, ou null>",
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

## Déroulement

1. Au premier message, la réponse contient `alert` et un nouveau `session_id`.
2. Une question fermée (`question`) demande la situation si elle n'est pas reconnue. Si le modèle en
   reconnaît une, `question` demande de la confirmer : bouton du scénario ou « Autre situation ».
   Seul un bouton lance un scénario.
3. Chaque étape (`instruction`) propose ses réponses dans `choices`, plus « Autre situation ».
4. Si une réponse n'est pas comprise, `question` redonne les mêmes boutons : garder l'étape affichée.
   Le champ `question` d'une étape, s'il est rempli, s'affiche juste au-dessus des boutons, aussi quand la réponse n'est pas comprise.
5. `end` termine le parcours.
6. Une réponse peut mener à une autre fiche (renvoi) : `source.sheet_id` change. Deux fiches peuvent avoir
   les mêmes identifiants d'étapes, donc toujours renvoyer `sheet_id` avec `step_id`.

Une session inconnue ou expirée (2 heures, ou redémarrage de l'API) repart du début avec l'alerte :
toujours garder le dernier `session_id` reçu.

Les textes fixes et les boutons sont dans la langue demandée. Une fiche qui n'existe qu'en français est
affichée en français, avec ses boutons : utiliser le champ `language` de la réponse pour l'affichage.
Les versions arabe et darija restent à relire par une personne.

## Voix

| Route | Requête | Réponse |
| --- | --- | --- |
| `POST /api/transcribe?language=fr` | Enregistrement audio dans le corps, 4 Mo au plus | `{"text": "..."}`, vide si rien n'est entendu |
| `POST /api/speak` | `{"session_id": "..."}` | Dernière réponse de la session, en audio WAV |

Erreurs : 422 (audio vide ou illisible), 413 (trop long), 404 (session inconnue) et 503 (voix
indisponible). Dans tous les cas, `/api/chat` continue de marcher. Détails : [`voix.md`](voix.md).

## Bilan

`POST /api/summary` avec `{"session_id": "...", "language": "fr"}` renvoie l'heure de début, la situation
choisie, la dernière réponse sur la respiration et chaque étape avec sa réponse et son heure. Réponse 404
si la session est inconnue. Détails : [`bilan.md`](bilan.md).

## Étiquettes

Elles sont définies dans [`api/labels.py`](../api/labels.py) et servent aussi d'identifiants de boutons.

- Scénarios : `arret_cardiaque`, `etouffement`, `hemorragie`, `brulure`, `inconscience`, `avc`
- Réponses : `oui`, `non`, `respire`, `ne_respire_pas`, `saigne`
- Autres étiquettes du modèle : `incertain`, `hors_perimetre`
- Boutons seulement : `suite`, `autre_situation`

## Points à valider par l'équipe

- La liste des étiquettes et des identifiants de boutons, avec Haron (T10).
- Le format des identifiants de fiche et d'étape, avec Hiba (T05 et T11).
- L'affichage de `choices` et de `emergency_numbers`, avec Soulaimane (T12).
- L'ajout du 112, une fois son libellé confirmé par une source officielle.
