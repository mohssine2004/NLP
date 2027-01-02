# Fiches de premiers secours

Une fiche par scénario, au format YAML. Le contenu médical est recopié mot pour mot depuis les
Références techniques nationales PSC de la Sécurité civile française (juillet 2026), jamais rédigé
ni traduit par un modèle de langage.

> **Démonstration académique.** Aucun professionnel de santé n'a relu ces fiches. Elles portent le
> statut `validee` seulement pour que l'application puisse les afficher pendant la présentation, et
> le champ `validateur` le dit. Avant tout usage réel, une relecture médicale est obligatoire,
> notamment pour l'adaptation au Maroc (numéros, défibrillateurs).

## Fichiers

Un fichier `<identifiant>.yaml` par scénario :

- `arret_cardiaque.yaml`
- `etouffement.yaml`
- `hemorragie.yaml` (hémorragie externe)
- `brulure.yaml`
- `inconscience.yaml`
- `avc.yaml`

## Champs obligatoires

| Champ | Description |
| --- | --- |
| `identifiant` | Identifiant unique, égal au nom du fichier sans `.yaml` |
| `scenario` | Scénario couvert (même valeur que `identifiant` pour l'instant) |
| `source` | Référence officielle de la fiche (document, édition) |
| `version` | Version de la fiche, par exemple `"0.1"` |
| `langue` | `fr`, `ar` ou `ary` (darija marocaine) |
| `statut_validation` | `non_validee`, `en_relecture` ou `validee` |
| `validateur` | Nom du professionnel de santé ayant relu la fiche |
| `etapes` | Liste des étapes (voir ci-dessous) |

## Format des étapes

Chaque étape devient un `Step` de `api/graph/sheets.py` : `identifiant` devient
`id`, `texte` devient `text` et `reponses` devient `next`.

```yaml
etapes:
  - identifiant: etape_1
    texte: "texte de test"
    reponses:
      oui: etape_2
      non: etape_3
    question: "question de test ?"
  - identifiant: etape_2
    texte: "texte de test"
    reponses:
      suite: etape_3
  - identifiant: etape_3
    texte: "texte de test"
    reponses:
      suite: null
```

- Les réponses permises sont celles de `api/labels.py` (`oui`, `non`, `respire`,
  `ne_respire_pas`, `saigne`) plus `suite`.
- La cible est l'identifiant d'une étape de la même fiche, un renvoi vers une autre
  fiche, ou `null` pour terminer.
- `question` est affichée au-dessus des boutons et lue à voix haute. Elle est obligatoire
  avec `oui` ou `non` pour qu'une fiche soit `validee`, car sans elle ces boutons peuvent
  être compris à l'envers. La formuler pour que « Oui » et « Non » n'aient qu'un seul sens.
  Elle est conseillée avec `respire` / `ne_respire_pas`. Ce n'est pas un texte de la source :
  une personne de l'équipe l'écrit et le professionnel de santé la valide.
- Une ligne commençant par « • » ou « – » est un élément de liste. Les appels de note de la source
  sont retirés, car ils seraient lus à voix haute.
- Un renvoi s'écrit `fiche:scenario` (première étape) ou `fiche:scenario/etape`, par
  exemple `suite: fiche:avc/etape_2`. Seuls les six scénarios sont possibles. L'ingestion
  refuse un renvoi vers une fiche ou une étape absente. Si la fiche visée n'est pas
  `validee`, l'application l'indique et rappelle le 141 et le 15.
- Le professionnel de santé valide aussi chaque renvoi et l'étape visée.
- `texte` est recopié mot pour mot : ne jamais le corriger ni le reformuler.
- Mettre `texte` et `version` entre guillemets : YAML lit `0.1` ou `non` sans
  guillemets comme un autre type.
- Une fiche dont `etapes` est vide est ignorée par l'ingestion, avec un message.

## Règles

- Le statut reste `non_validee` tant qu'un professionnel de santé n'a pas relu
  la fiche ; il passe à `en_relecture` pendant la relecture, puis à `validee`.
- Les consignes ne sont pas des documents PDF dans ce dossier : le dépôt est
  public, il faut vérifier les droits de réutilisation avant d'ajouter une
  source.
- `tests/test_fiches.py` vérifie les champs, l'unicité des identifiants, les
  langues et les statuts autorisés. La conversion vers `Sheet` est dans
  `api/ingestion/fiches.py` et les tests d'ingestion dans `tests/test_ingestion.py`.
