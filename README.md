# NLP

Assistant conversationnel de premiers secours, écrit et vocal, en français, arabe et darija marocaine.

Le modèle de langage sert uniquement à classifier ce que dit l'utilisateur. Les consignes sont
restituées mot pour mot depuis des fiches validées, en suivant un arbre de décision fixe (LangGraph).
Tout est hébergé localement avec Docker Compose, sans service d'IA dans le cloud.

> **État actuel : squelette.** Le chatbot, la classification, l'arbre de décision, l'ingestion
> et la voix ne sont pas encore développés. Cette application ne doit pas être utilisée en situation réelle.

## Équipe

- El Addaoui Mohssine
- Haron Jadid
- Hiba Ben Adou
- Soulaimane Lakhdar

Professeur : Khalid AMECHNOUE

École Nationale des Sciences Appliquées de Tanger (ENSA Tanger)

## Lancer le projet

Prérequis : Docker avec Docker Compose, et environ 10 Go d'espace disque libre (l'image Ollama est
volumineuse). Aucun GPU n'est nécessaire.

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

Aucun modèle n'est téléchargé au démarrage.

Pour arrêter :

```bash
docker compose down
```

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
├── docker-compose.yml    # proxy, api, web, ollama, qdrant
├── .env.example          # variables de configuration
├── pytest.ini            # configuration des tests
├── proxy/                # Caddyfile (HTTPS local et routage)
├── api/                  # API FastAPI
│   ├── main.py           # route GET /health
│   ├── config.py         # configuration lue dans l'environnement
│   ├── schemas.py        # format des échanges avec la PWA
│   ├── graph/            # TODO : arbre de décision
│   ├── classification/   # TODO : classification des messages
│   ├── guardrails/       # TODO : garde-fous
│   └── ingestion/        # TODO : ingestion des fiches
├── web/                  # application React (PWA)
├── speech/               # TODO : Whisper et synthèse vocale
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
