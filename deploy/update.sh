#!/bin/bash
# Gets the newest version of the app from GitHub:  sudo deploy/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

copy="$(docker compose exec -T backup bash /backup.sh now)"
echo "$(git rev-parse HEAD) $copy" > backups/version-before-update
git fetch origin main
git checkout --quiet main
git merge --ff-only origin/main
if docker compose up --build --detach --wait; then
    echo "Done. If something is wrong: sudo deploy/go-back.sh"
else
    echo "The new version does not start. To go back: sudo deploy/go-back.sh" >&2
    exit 1
fi
