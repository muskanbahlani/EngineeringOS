#!/bin/bash
# Goes back to the version and the data from just before the last update:
#   sudo deploy/go-back.sh
# The data goes back too, because an old version cannot read a newer database.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f backups/version-before-update ] || { echo "There was no update yet." >&2; exit 1; }
read -r commit copy < backups/version-before-update
echo "This goes back to version ${commit:0:7} and the data in $copy."
echo "Everything that people did after that is lost."
if [ "${1:-}" != "--yes" ]; then
    read -rp "Type yes: " answer
    [ "$answer" = "yes" ] || exit 1
fi
git checkout --quiet --detach "$commit"
exec deploy/restore.sh "$copy" --yes
