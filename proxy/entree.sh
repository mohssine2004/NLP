#!/bin/sh
set -eu

# Sans clé dans .env, une clé au hasard est créée à chaque démarrage. Elle n'est jamais affichée.
if [ -z "${API_KEY:-}" ]; then
	API_KEY=$(head -c 32 /dev/urandom | sha256sum | cut -c1-64)
fi
case "$API_KEY" in
*[!A-Za-z0-9_-]*)
	echo "API_KEY : utiliser seulement des lettres, des chiffres, - et _." >&2
	exit 1
	;;
esac

# Un navigateur n'envoie pas de nom quand on ouvre une adresse IP : Caddy utilise alors la dernière
# adresse de la liste pour choisir le certificat.
DEFAULT_SNI=$(printf '%s' "${SITE_ADDRESS##*,}" | tr -d ' ')
export API_KEY DEFAULT_SNI
exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
