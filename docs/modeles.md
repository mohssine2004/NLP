# Modèles locaux

Les deux modèles tournent dans le service `ollama`, sur CPU et sans service cloud.

| Rôle | Modèle exact | Identifiant | Taille | Licence |
| --- | --- | --- | --- | --- |
| Choisir une étiquette | `qwen2.5:3b` (3,1 milliards de paramètres, Q4_K_M) | `357c53fb659c` | 1,9 Go | Qwen Research |
| Rechercher les fiches | `bge-m3` (F16, vecteurs de 1024 valeurs) | `790764642607` | 1,2 Go | MIT |

L'image `ollama/ollama:0.40.22` occupe en plus 8,55 Go.

## Choix du modèle de langage

Le rapport propose Qwen2.5-14B (9,0 Go). Il est trop grand pour la machine utilisée, qui n'a pas de
GPU utilisable. Deux modèles de la même famille ont été comparés sur leur taille :

- `qwen2.5:3b` (1,9 Go) : retenu, car il laisse de la mémoire aux autres services ;
- `qwen2.5:7b` (4,7 Go) : non testé, probablement trop lent sur ce CPU.

## Installation

```bash
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3
docker compose exec ollama ollama list
```

Les modèles restent dans le volume Docker `ollama_data`. Sans eux, le projet démarre quand même.

Vérifier que l'API voit les deux modèles :

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://ollama:11434/api/tags').read().decode())"
```

## Machine utilisée

- Processeur : AMD Ryzen 5 5600H (6 cœurs, 12 threads), ordinateur portable sur secteur
- Mémoire : 13,5 Go, tous accessibles à Docker
- Disque libre avant l'installation : 60 Go
- GPU : NVIDIA RTX 3060 Mobile en panne matérielle, donc non utilisé
- Système : Linux, Docker 29.10.1

## Temps mesurés

Mesures du 1er janvier 2027, depuis le conteneur `api`, sur une machine au repos. Le modèle de langage
choisit une étiquette parmi 8, avec une sortie JSON limitée à ces étiquettes et une température de 0.
Les messages sont courts, en français, arabe et darija. Le prompt fait environ 100 tokens.

| Mesure | Essais | Médiane | Minimum | Maximum |
| --- | --- | --- | --- | --- |
| `qwen2.5:3b`, premier appel | 4 | 4,5 s | 4,4 s | 5,4 s |
| `qwen2.5:3b`, premier appel, fichiers absents du cache disque | 2 | 5,0 s | 4,9 s | 5,0 s |
| `qwen2.5:3b`, appels suivants | 24 | 1,2 s | 1,07 s | 1,49 s |
| `qwen2.5:3b`, appels suivants, deux modèles chargés | 12 | 1,1 s | 0,86 s | 1,18 s |
| `bge-m3`, premier appel | 3 | 1,6 s | 1,6 s | 1,6 s |
| `bge-m3`, appels suivants | 12 | 0,03 s | 0,03 s | 0,04 s |

Mémoire occupée par les modèles chargés : 2,2 Go pour `qwen2.5:3b` et 1,2 Go pour `bge-m3`.

La cible de 2 s est atteinte une fois le modèle chargé, mais pas au premier appel.

## Limites

- **Machine chargée :** avec un jeu et un navigateur actifs, les appels suivants ont pris de 1,6 à
  2,9 s (jusqu'à 3,0 s avec les deux modèles chargés) et le premier de 10,2 à 12,4 s. L'écran
  abandonne après 10 s.
- **Premier appel :** par défaut, Ollama décharge un modèle après 5 minutes sans appel. T10 devra
  prévoir de le charger à l'avance et de le garder en mémoire (`keep_alive`).
- **Qualité non mesurée :** ces essais mesurent seulement le temps. Des erreurs ont été vues,
  surtout en darija écrite en lettres latines, souvent classée `incertain`. Le taux de réussite sera mesuré
  dans T10 avec les messages de T04.
- **Autre prompt :** un prompt plus long augmentera les temps.
- **GPU :** il n'y a pas de `docker-compose.gpu.yml`, car il n'a pas pu être testé.
- **Licence :** celle de `qwen2.5:3b` est une licence de recherche. La relire avant tout autre usage.

## Supprimer les modèles

```bash
docker compose exec ollama ollama rm qwen2.5:3b bge-m3
```
