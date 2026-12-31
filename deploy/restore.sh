#!/bin/bash
# Puts an old copy of the database back:  sudo deploy/restore.sh NAME.dump
# Everything that people did after that copy is lost.
set -euo pipefail
cd "$(dirname "$0")/.."

file="$(basename "${1:-}")"
if [ ! -f "backups/$file" ]; then
    echo "Use: sudo deploy/restore.sh NAME.dump"
    echo "These copies are in the folder backups:"
    ls backups
    exit 1
fi
if [ "${2:-}" != "--yes" ]; then
    read -rp "Replace the live data with $file? Type yes: " answer
    [ "$answer" = "yes" ] || exit 1
fi

docker compose build
docker compose stop caddy frontend backend
if ! docker compose run --rm --no-deps backup restore "$file"; then
    docker compose up --detach --wait
    echo "This copy could not be loaded. The app runs again, with its data unchanged." >&2
    exit 1
fi
docker compose up --detach --wait
echo "Done. The app runs with the data of $file."
