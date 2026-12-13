# Caddy with the Cloudflare DNS module (for the wildcard certificate via the DNS-01 challenge).
FROM caddy:2.11-builder-alpine AS build
RUN xcaddy build --with github.com/caddy-dns/cloudflare

FROM caddy:2.11-alpine
COPY --from=build /usr/bin/caddy /usr/bin/caddy
