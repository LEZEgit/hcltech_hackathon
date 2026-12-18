#!/usr/bin/env bash
# Pull the latest code and (re)start the backend with HTTPS. Run on the server:
#   cd ~/app/backend && bash deploy/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "Missing backend/.env - copy it from your PC first (see README)."; exit 1; }
grep -q '^DOMAIN=..*' .env || { echo "Set DOMAIN=<you>.duckdns.org in backend/.env first."; exit 1; }

git pull --ff-only
docker compose --profile https up -d --build
docker image prune -f >/dev/null

DOMAIN=$(grep '^DOMAIN=' .env | cut -d= -f2- | tr -d '"'"'"' \r')
echo "Waiting for the API to start..."
for _ in $(seq 1 60); do
  if curl -fsS http://localhost:8000/health >/dev/null 2>&1; then
    echo "API is up. Public URL: https://$DOMAIN/docs"
    echo "(The first HTTPS request can take ~30 s while Caddy gets the certificate.)"
    exit 0
  fi
  sleep 2
done
echo "API did not become healthy. Logs:"
docker compose logs --tail 50 api
exit 1
