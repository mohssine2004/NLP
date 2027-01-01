# Position et bilan pour les secours

## Position (BF09)

À l'ouverture, le navigateur demande l'autorisation d'utiliser la position. Les coordonnées, leur précision
et l'heure s'affichent pour que le témoin les dicte au 141 ou au 15. Si la position est refusée ou
introuvable, il écrit une adresse ou un lieu connu.

**La position et le lieu restent sur le téléphone.** Ils ne sont envoyés ni à l'API, ni à un service de
carte, et disparaissent quand la page est rechargée. L'application n'appelle pas et n'envoie rien aux secours.

Le navigateur n'autorise la position qu'en HTTPS ou sur `localhost`.

## Bilan (BF10)

Le bouton « Voir le bilan pour les secours » est disponible dès la première réponse. Le bilan a un format
fixe, sans modèle de langage :

| Élément | Origine |
| --- | --- |
| Début, situation choisie, étapes et réponses avec leurs heures | Session gardée en mémoire par l'API |
| Respiration | Dernière réponse « Respire » ou « Ne respire pas », que le témoin peut corriger |
| Conscience et « Que s'est-il passé ? » | Indiqués par le témoin, sur le téléphone seulement |
| Position | Téléphone seulement |

Rien n'est déduit : une information absente est notée « Non renseigné ». Si l'API ne répond pas, les éléments
gardés sur le téléphone restent visibles.

Le bilan est perdu si la page est rechargée. Il n'est ni enregistré, ni envoyé.

## Limites

- Non testé avec un vrai GPS, ni avec des secouristes. Le contenu du bilan reste à valider avec un
  professionnel.
- Les textes arabes et darija ajoutés dans `web/src/i18n.js` sont à relire.
