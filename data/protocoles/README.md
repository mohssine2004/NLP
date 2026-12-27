# Fiches de premiers secours

Une fiche par scénario, au format YAML. Le contenu médical est recopié par
Hiba depuis les sources officielles (recommandations ERC 2025, guides de la
Croix-Rouge et du Croissant-Rouge), jamais rédigé ni traduit par un modèle de
langage, puis relu par un professionnel de santé.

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
| `etapes` | Liste des étapes ; vide tant que le découpage n'est pas fait (T11) |

## Règles

- Le statut reste `non_validee` tant qu'un professionnel de santé n'a pas relu
  la fiche ; il passe à `en_relecture` pendant la relecture, puis à `validee`.
- Les consignes ne sont pas des documents PDF dans ce dossier : le dépôt est
  public, il faut vérifier les droits de réutilisation avant d'ajouter une
  source.
- `tests/test_fiches.py` vérifie les champs, l'unicité des identifiants, les
  langues et les statuts autorisés.
