# Voix

Le témoin peut parler au lieu d'écrire, et les réponses sont lues à voix haute. Tout reste local :
l'audio n'est envoyé à aucun service externe, ni enregistré sur le disque, ni écrit dans les journaux.

> **Résultat : utilisable en français et en arabe, pas fiable en darija** (62 % de mots faux). Les mesures
> ci-dessous utilisent une voix de synthèse : elles doivent être refaites avec de vraies personnes.

## Fonctionnement

1. Le navigateur enregistre au plus 20 secondes, puis envoie l'audio à `POST /api/transcribe`.
2. Le service `speech` le transcrit avec Whisper. Sans parole, le texte est vide.
3. Au début, le texte est envoyé comme un message écrit. Si le modèle reconnaît une situation, le
   témoin la confirme avec un bouton.
4. **Pendant une étape, le texte est seulement placé dans le champ : le témoin le vérifie puis
   l'envoie.** Dans nos essais, Whisper a transcrit « نعم » (oui) par « لا » (non).
5. `POST /api/speak` lit la dernière réponse de la session avec Piper. L'API n'accepte aucun texte libre :
   seuls les textes fixes et les fiches validées peuvent être lus.

Si la voix est en panne ou si le micro est refusé, le texte, les boutons et les numéros restent utilisables.

## Installation

```bash
docker compose up -d --build
docker compose exec speech python modeles.py
```

Le téléchargement (environ 610 Mo) est à faire une seule fois. Il reste dans le volume `speech_models`.

| Rôle | Modèle | Licence |
| --- | --- | --- |
| Transcription | Whisper `small` (ou `base`), avec faster-whisper sur CPU | MIT |
| Voix française | Piper `fr_FR-siwis-medium` | CC-BY 4.0 |
| Voix arabe, utilisée aussi pour la darija | Piper `ar_JO-kareem-medium` | À vérifier : la fiche du modèle renvoie au dépôt des données |

Le logiciel Piper est sous licence GPL-3.0. Il reste dans son propre conteneur.

Le navigateur n'autorise le micro qu'en HTTPS ou sur `localhost`.

## Mesures

Mesures du 1er janvier 2027 sur un Intel Core i5-8365U sans GPU : 13 phrases de T04 par langue, lues par
Piper puis compressées comme dans le navigateur.

| Modèle | Français, mots faux | Arabe | Darija (lettres arabes) | Temps par phrase |
| --- | --- | --- | --- | --- |
| **`small` (actuel)** | 8 % | 11 % | 62 % | 5,4 à 5,6 s |
| `base` | 16 % | 32 % | 70 % | 1,9 à 2,3 s |

La cible de 5 s du rapport n'est donc pas atteinte avec `small` sur cette machine. `small` est gardé, car il
fait nettement moins d'erreurs. Pour un ordinateur trop lent, mettre `WHISPER_MODEL=base` dans `.env`, puis
relancer les deux commandes d'installation.

## Limites

- Whisper n'a pas de mode darija : elle est traitée comme de l'arabe. Il n'existe pas non plus de voix
  Piper en darija.
- Le rapport prévoit des consignes préenregistrées et validées. Piper est la solution de remplacement
  citée dans le rapport, à garder tant que ces enregistrements n'existent pas.
- Non testé avec de vraies personnes, du bruit, un vrai téléphone ou un lecteur d'écran.
