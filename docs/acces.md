# Accès à l'application

Le proxy Caddy est le seul service joignable depuis l'extérieur. Il gère le HTTPS, demande une clé sur
`/api` et limite le nombre de requêtes.

## Ouvrir l'application sur un téléphone

Le PC et le téléphone doivent être sur le même réseau Wi-Fi.

1. Trouver l'adresse IP du PC : `ipconfig` sous Windows, ligne « Adresse IPv4 » de la carte Wi-Fi.
2. Dans `.env`, mettre cette adresse en dernier : `SITE_ADDRESS=localhost, 192.168.1.20`.
3. Lancer `docker compose up -d`.
4. Sur le téléphone, ouvrir `https://192.168.1.20` et accepter l'avertissement du certificat.

L'avertissement vient du certificat créé localement par Caddy. Après l'avoir accepté, la page, le micro et
la position peuvent être utilisés. Pour installer l'application, le téléphone doit en plus faire confiance à
l'autorité de Caddy. Ce fichier se copie avec :

```bash
docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt caddy-local.crt
```

Ne l'installer que sur un téléphone de test, et le retirer ensuite.

Si la page ne s'ouvre pas, vérifier que le pare-feu du PC accepte Docker sur les réseaux publics et que le
Wi-Fi autorise les appareils à communiquer entre eux. Certains réseaux d'école ou d'hôtel le bloquent : un
partage de connexion depuis un téléphone fonctionne alors mieux.

## Clé d'accès

Toute requête sur `/api`, sauf `/api/health`, doit fournir la clé `API_KEY` : dans l'en-tête `X-API-Key`,
ou dans un cookie. Sinon, la réponse est 401.

La PWA ne contient aucune clé. Elle demande `/acces`, qui dépose la clé dans un cookie illisible par
JavaScript (`HttpOnly`), envoyé seulement en HTTPS et par ce site (`SameSite=Strict`).

**Limite :** toute personne qui peut ouvrir l'application peut aussi obtenir ce cookie. La clé bloque les
appels directs et les autres sites, mais n'identifie personne. Un témoin en urgence ne doit pas avoir à se
connecter.

Si `API_KEY` est vide, une clé au hasard est créée à chaque démarrage. La PWA en redemande une seule fois
après une réponse 401.

## Limite de débit

Par défaut, 120 requêtes par minute et par adresse (`RATE_LIMIT`), clé valide ou non. Au-delà, la réponse
est 429 et l'écran propose de réessayer. Les numéros d'urgence restent visibles.

Avec Docker Desktop, le proxy voit souvent la même adresse pour tous les appareils : la limite est alors
partagée entre eux.
