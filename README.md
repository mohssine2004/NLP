# NLP

Assistant conversationnel de premiers secours, écrit et vocal, en français, arabe et darija marocaine.

Le modèle de langage sert uniquement à classifier ce que dit l'utilisateur. Les consignes sont
restituées mot pour mot depuis des fiches validées, en suivant un arbre de décision fixe (LangGraph).
Tout est hébergé localement avec Docker Compose, sans service d'IA dans le cloud.

> **État actuel : en développement.** L'arbre de décision fonctionne avec des boutons et des
> messages écrits, mais la classification fait encore des erreurs. La voix est peu fiable en
> darija et le contenu des fiches n'est pas encore prêt. Cette application ne doit pas être utilisée en situation réelle.

## Équipe

- El Addaoui Mohssine
- Haron Jadid
- Hiba Ben Adou
- Soulaimane Lakhdar

Professeur : Khalid AMECHNOUE

École Nationale des Sciences Appliquées de Tanger (ENSA Tanger)

## Lancer le projet

Prérequis : Docker avec Docker Compose, et environ 10 Go d'espace disque libre (l'image Ollama est
volumineuse), plus 3,1 Go pour les modèles. Aucun GPU n'est nécessaire.

```bash
docker compose up --build
```

| Adresse | Contenu |
| --- | --- |
| <https://localhost> | Application web |
| <https://localhost/api/health> | État de l'API |

Le certificat HTTPS est créé localement par Caddy : le navigateur affiche un avertissement à la
première visite. Avec `curl`, ajouter l'option `-k`.

Si les ports 80 ou 443 sont déjà pris, copier `.env.example` vers `.env` et modifier `HTTP_PORT` et
`HTTPS_PORT`.

Aucun modèle n'est téléchargé au démarrage. Pour installer `qwen2.5:3b` (choix d'une étiquette) et
`bge-m3` (recherche des fiches) :

```bash
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3
```

Tailles, temps mesurés et limites : [`docs/modeles.md`](docs/modeles.md). Classification des messages
et taux de réussite : [`docs/classification.md`](docs/classification.md).

Pour installer la transcription et la lecture à voix haute (environ 610 Mo) :

```bash
docker compose exec speech python modeles.py
```

Fonctionnement, mesures et limites : [`docs/voix.md`](docs/voix.md).

## Ingérer les fiches dans Qdrant

Après avoir rempli des fiches dans `data/protocoles/` :

```bash
docker compose up -d
docker compose exec api python -m ingestion
```

L'ingestion lit les YAML, calcule un embedding bge-m3 par étape via Ollama et
les enregistre dans Qdrant (collection `protocoles`), sans modifier le texte.
Elle est rejouable sans doublons et aligne Qdrant sur le dossier : les fiches
supprimées, vidées (`etapes: []`) ou renommées sont retirées. En cas de fiche
invalide ou de dossier introuvable, l'injection s'arrête sans rien supprimer.
Une fiche sans étape ou non validée n'est pas affichée par l'application.

Pour arrêter :

```bash
docker compose down
```

## Tester la PWA sur téléphone

1. Sur le PC, dans `web/`, lancer `npm ci`, puis `npm run build` et
   `npm run preview -- --host 127.0.0.1 --port 4173 --strictPort`.
2. Sur Android, activer le débogage USB et connecter le téléphone au PC.
   Autoriser ce PC, puis lancer `adb reverse tcp:4173 tcp:4173` avec les outils Android.
3. Dans Chrome sur le téléphone, ouvrir <http://localhost:4173>. Ce tunnel USB permet
   de tester la version compilée sur localhost sans certificat à installer.
4. Vérifier que 141 (SAMU) et 15 (Protection civile) sont visibles sans défilement.
   Toucher chaque lien et vérifier le numéro proposé sans lancer d'appel.
5. Dans le menu de Chrome, installer l'application puis l'ouvrir depuis son icône.
   Fermer l'application, débrancher le câble, couper le Wi-Fi et les données mobiles,
   puis la rouvrir. Les deux numéros doivent rester visibles.
6. Après le test, désactiver le débogage USB.

## Tester la conversation

Dans PowerShell, à la racine du dépôt, lancer les services avec des fiches factices.

```powershell
$env:FAKE_SHEETS = "true"
docker compose up -d --build proxy
```

Ouvrir <https://localhost>. Pour développer, lancer `npm ci` puis `npm run dev` dans
`web/`. Seul le serveur de développement transmet `/api` à Caddy sur le port 443.
Pour tester la conversation sur Android par USB, reprendre les étapes de connexion
ci-dessus avec `adb reverse tcp:5173 tcp:5173` et <http://localhost:5173>
si Vite utilise le port 5173.

1. Envoyer « texte de test », choisir un scénario puis suivre les boutons jusqu’à la fin.
2. Recommencer et choisir « Autre situation » pendant une étape.
3. Couper le réseau et vérifier que les numéros restent visibles. Rétablir la connexion
   et réessayer. La session reste en mémoire jusqu’au rechargement de la page.
4. Remettre `$env:FAKE_SHEETS = "false"` puis lancer `docker compose up -d api`.
   Sans fiche validée, le choix d’un scénario indique son indisponibilité.

Le sélecteur indique la langue demandée. Le sens de lecture suit la langue renvoyée
par l’API, qui peut encore répondre en français.

## Lancer le test

Avec Python 3.11 ou plus récent. Sous Windows (PowerShell) :

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r tests/requirements.txt
.venv\Scripts\python -m pytest
```

Sous Linux ou macOS :

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
.venv/bin/python -m pytest
```

Sous Windows, ne pas utiliser le Python de MSYS2 : les paquets précompilés n'y sont pas compatibles.

## Structure

```text
NLP/
├── docker-compose.yml    # proxy, api, web, speech, ollama, qdrant
├── .env.example          # variables de configuration
├── pytest.ini            # configuration des tests
├── proxy/                # Caddyfile (HTTPS local et routage)
├── api/                  # API FastAPI
│   ├── main.py           # routes /health, /chat, /summary, /transcribe et /speak
│   ├── config.py         # configuration lue dans l'environnement
│   ├── schemas.py        # format des échanges avec la PWA
│   ├── labels.py         # étiquettes communes
│   ├── graph/            # arbre de décision (LangGraph)
│   ├── ingestion/        # ingestion des fiches dans Qdrant
│   ├── classification/   # classification des messages (Ollama)
│   └── guardrails/       # journaux masqués (Presidio) et trace anonymisée
├── web/                  # application React (PWA)
├── speech/               # service vocal : Whisper et Piper
├── data/protocoles/      # fiches validées (vide)
├── tests/                # tests de l'API
└── docs/                 # documentation, dont api.md (format des échanges)
```

Seul le proxy publie des ports. Les autres services restent sur un réseau Docker privé.

## Sprints

| Sprint | Contenu | Livrable |
| --- | --- | --- |
| 0 | Cadrage, besoins, conception, technologies | Rapport du sprint 0 |
| 1 | Docker Compose, API, collecte et ingestion des fiches | Base de protocoles interrogeable |
| 2 | Classification et arbre de décision | Guidage texte pour les six scénarios |
| 3 | Interface, voix et localisation | PWA vocale |
| 4 | Bilan, garde-fous, journaux, tests | Version de démonstration |
