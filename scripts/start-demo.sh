#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-investigation-ui-check}"
export FRONTEND_PORT="${FRONTEND_PORT:-15174}"
export API_PORT="${API_PORT:-18001}"
export PROVIDER=fake
export ENABLE_FAKE_PROVIDER=true

echo 'Starting the synthetic-data demo with the explicitly enabled test provider.'
echo 'Checking Docker Engine. Docker Desktop must show Engine running.'
if ! timeout 30s docker info >/dev/null 2>&1; then
  echo 'Docker Engine is unavailable. Start Docker Desktop, wait for Engine running, then retry.' >&2
  exit 1
fi

docker compose -p "$COMPOSE_PROJECT_NAME" up --build -d
echo 'Waiting for the API and frontend to become ready...'
for ((attempt=1; attempt<=90; attempt++)); do
  if curl --fail --silent --max-time 3 "http://127.0.0.1:${API_PORT}/health/ready" >/dev/null &&
     curl --fail --silent --max-time 3 "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null; then
    docker compose -p "$COMPOSE_PROJECT_NAME" ps
    printf '\nApplication: http://127.0.0.1:%s\nAPI docs:    http://127.0.0.1:%s/docs\n' "$FRONTEND_PORT" "$API_PORT"
    exit 0
  fi
  sleep 2
done

echo 'The application did not become ready. Inspect the service logs:' >&2
printf 'docker compose -p %s logs --tail=100 frontend api worker migrate db\n' "$COMPOSE_PROJECT_NAME" >&2
exit 1
