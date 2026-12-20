# Prompts du sprint 1

Un prompt par ticket, prêt à copier dans un assistant IA de code (Claude Code, Copilot, etc.).
Les prompts du sprint 2 seront ajoutés quand le sprint 1 sera fusionné.

| Responsable | Prompt | Ticket | Branche |
| --- | --- | --- | --- |
| Haron Jadid | [T03](T03.md) | #3 | `t03-ollama-modeles` |
| Haron Jadid | [T04](T04.md) | #4 | `t04-messages-test` |
| Hiba Ben Adou | [T05](T05.md) | #5 | `t05-fiches` |
| Hiba Ben Adou | [T06](T06.md) | #6 | `t06-ingestion-qdrant` |
| Soulaimane Lakhdar | [T07](T07.md) | #7 | `t07-caddy` |
| Soulaimane Lakhdar | [T08](T08.md) | #8 | `t08-pwa` |

## Marche à suivre

1. Récupérer le projet : `git clone https://github.com/mohssine2004/NLP.git`, ou `git pull` sur `main`.
2. Installer et connecter GitHub CLI (`gh auth login`), pour que l'assistant lise le ticket et ouvre
   la pull request.
3. Dans le tableau « NLP Premiers Secours », passer son ticket en **In Progress**.
4. Ouvrir l'assistant dans le dossier du projet et coller le prompt de son ticket.
5. Répondre à ses questions : il doit vous demander les décisions au lieu de les prendre seul.
6. Relire ce qu'il a fait. L'assistant pousse sur une branche et ouvre une pull request.
7. Mohssine relit et fusionne la pull request. Le ticket passe alors en **Done**.

## Règles pour tout le monde

- Ne jamais pousser directement sur `main` et ne jamais utiliser `git push --force`.
- Ne jamais committer `.env`, une clé, un modèle ou des données.
- Aucune consigne médicale écrite par une IA : les fiches viennent des sources officielles et sont
  relues par un professionnel de santé.
