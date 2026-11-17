#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
action="${1:-status}"
case "$action" in
  start|stop|status) ;;
  *) echo 'Usage: bash scripts/assistant.sh [start|stop|status]' >&2; exit 2 ;;
esac
docker compose -p "${COMPOSE_PROJECT_NAME:-investigation-ui-check}" exec -T api python -m app.assistant_control "$action"
