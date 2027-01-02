# L'image officielle de Caddy ne limite pas le débit : on ajoute un module.
FROM caddy:2.11.9-builder AS build
RUN xcaddy build v2.11.9 --with github.com/mholt/caddy-ratelimit@v0.1.0

FROM caddy:2.11.9
COPY --from=build /usr/bin/caddy /usr/bin/caddy
COPY entree.sh /entree.sh
CMD ["sh", "/entree.sh"]
