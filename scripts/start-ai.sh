#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ ! -f .env && -z "${OPENAI_API_KEY:-}" ]]; then
  echo 'Create .env first: cp -n .env.example .env' >&2
  echo 'Then edit .env with notepad.exe .env and set OPENAI_API_KEY. Do not paste the key into chat.' >&2
  exit 1
fi

export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-investigation-ui-check}"
export FRONTEND_PORT="${FRONTEND_PORT:-15174}"
export API_PORT="${API_PORT:-18001}"
export PROVIDER=openai
export ENABLE_FAKE_PROVIDER=false

echo 'Starting the OpenAI-powered application. Replies use your configured model.'
if ! timeout 30s docker info >/dev/null 2>&1; then
  echo 'Start Docker Desktop and wait for Engine running, then retry.' >&2
  exit 1
fi
docker compose -p "$COMPOSE_PROJECT_NAME" up --build -d
# Refresh nginx's resolved backend address after an API container replacement.
docker compose -p "$COMPOSE_PROJECT_NAME" restart frontend
echo 'Waiting for API configuration, database and frontend readiness...'
for ((attempt=1; attempt<=90; attempt++)); do
  if curl --fail --silent --max-time 3 "http://127.0.0.1:${API_PORT}/health/ready" >/dev/null &&
     curl --fail --silent --max-time 3 "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null; then
    printf '\nApplication: http://127.0.0.1:%s\nOpenAI provider enabled. Model access is checked on the first actual request.\n' "$FRONTEND_PORT"
    docker compose -p "$COMPOSE_PROJECT_NAME" exec -T api python -m app.assistant_control status
    echo 'Assistant-only controls: bash scripts/stop-assistant.sh / bash scripts/start-assistant.sh'
    exit 0
  fi
  sleep 2
done
echo 'Startup is not ready. Check OPENAI_API_KEY/OPENAI_MODEL in .env and inspect docker compose logs.' >&2
exit 1
