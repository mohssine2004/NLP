# Journaux et données personnelles

Le message du témoin n'est jamais écrit dans les journaux, qu'il soit écrit ou dicté.

## Trace des sessions

L'API écrit une ligne JSON par échange (besoin BF12). Pour la lire :

```bash
docker compose logs --no-log-prefix api
```

| Champ | Contenu |
| --- | --- |
| `heure` | Date et heure UTC |
| `session` | Empreinte de la session ; l'identifiant réel n'est pas écrit |
| `saisie` | `bouton` ou `texte` |
| `langue`, `scenario`, `etiquette` | Valeurs de `api/labels.py` |
| `fiche`, `version` | Fiche utilisée |
| `fiche_suivante` | Nouvelle fiche après un renvoi, sinon vide |
| `etape`, `etape_suivante` | Étape affichée avant, puis après |
| `reponse` | Type de réponse (`kind`) |

Ces lignes restent dans les journaux Docker et disparaissent avec le conteneur. Une vraie mise en service
demande de fixer une durée de conservation et de vérifier les formalités auprès de la CNDP.

## Masquage avec Presidio

Deuxième protection : toutes les autres lignes des journaux passent par Presidio. Il remplace les numéros
de téléphone et autres longs numéros, adresses électroniques, CIN, positions GPS, adresses IP et
identifiants de session. Si le masquage échoue, la ligne entière est cachée.

Limite : un nom n'est reconnu qu'après une formule comme « je m'appelle » ou « smiti ». Ce masquage ne
suffit donc pas pour conserver ou publier des messages.
