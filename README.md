# cob

A landing page for small tools for two. Plain site plus a tiny Python API in one container, with no database.

## Tools

### Swedish groceries (`/groceries/`)
- 46 hand-written Swedish staples, each with a photo and a short "why Swedes buy this" note.
- Photos come from [Open Food Facts](https://world.openfoodfacts.org) (Sweden-filtered search), cached on disk. A photo that isn't the named brand is labelled "Example photo". About 6 items have no photo.
- "Search wider" looks up anything else in Open Food Facts.
- Saved items are kept in `DATA_DIR/saved.json`.

Edit `staples.json` to add or change staples.

### Copy & paste (`/snippets/`)
- Labelled snippets (address, phone numbers, etc.) with tags and a search box. One tap copies the value. Pinned ones sort first.
- Stored in `DATA_DIR/snippets.json`. It is plain text with no login, so don't keep passwords or card numbers here.

## Run locally

    DATA_DIR=./data python3 server.py     # http://localhost:8000

## Docker

    docker build -t cob .
    docker run -p 8000:8000 -v cob-data:/data cob

## Homelab (Traefik)

Add `cob/docker-compose.yml` to the homelab include list, using the same labels as your other services:

```yaml
services:
  cob:
    build: https://github.com/bradmartin333/cob.git#main   # or a local path
    image: cob:local
    container_name: cob
    restart: unless-stopped
    security_opt: [no-new-privileges:true]
    volumes:
      - cob-data:/data
    networks: [proxy]
    labels:
      - "traefik.enable=true"
      - "traefik.docker.network=proxy"
      - "traefik.http.routers.cob.rule=Host(`${COB_DOMAIN}`)"
      - "traefik.http.routers.cob.entrypoints=websecure"
      - "traefik.http.routers.cob.tls=true"
      - "traefik.http.routers.cob.tls.certresolver=cloudflare"
      - "traefik.http.services.cob.loadbalancer.server.port=8000"
volumes:
  cob-data:
networks:
  proxy:
    external: true
```

There is no login, so keep it behind your tailnet or an auth middleware rather than public.

