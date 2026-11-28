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

## Homelab (tailnet only)

cob has no login, so it is not public. In the homelab repo (`cob/docker-compose.yml`) it has no Traefik router and no Cloudflare tunnel route. The port is published on the tailnet IP only:

- Reach it at `http://<tailscale-ip>:8008`.
- The image is built from this repo's GitHub `main` branch (override with `COB_BRANCH`). `scripts/redeploy.sh` rebuilds it on each run. Watchtower is disabled for it because it can't rebuild a build context.
- Data lives in `/srv/docker-data/cob`, which the homelab backup covers. The image runs as uid 10001, so run `sudo chown 10001:10001 /srv/docker-data/cob`.
- The compose file needs `TAILSCALE_IP` set in the homelab root `.env`.

If you ever expose it publicly, put an auth middleware in front of it first.
