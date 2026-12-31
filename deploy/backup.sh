#!/bin/bash
# Runs inside the "backup" container.
#
#   every-day      make a copy each day, and keep the newest 14
#   now            make a copy now, and print its name
#   test           load the newest copy into a spare database and compare it
#   restore FILE   replace the database with a copy. Use deploy/restore.sh for this.
set -euo pipefail
umask 077 # the copies hold emails and password hashes, so only root may read them

DATABASE=engineeringos
SPARE=engineeringos_restore
KEEP=14
cd /backups

make_copy() {
    local name
    name="$(date -u +%Y-%m-%d_%H-%M-%S).dump"
    # ".partial" first, so that a copy that stopped halfway never looks like a good one.
    # "|| return" is needed, because "set -e" is off when a caller handles the error.
    pg_dump --format=custom --file="$name.partial" "$DATABASE" || return 1
    pg_restore --list "$name.partial" > /dev/null || return 1
    mv "$name.partial" "$name"
    find . -name '*.dump' | sort -r | tail -n "+$((KEEP + 1))" | xargs -r rm --
    find . -name '*.partial' -delete
    echo "$name"
}

load_into_spare() {
    dropdb --if-exists --force "$SPARE"
    createdb "$SPARE"
    pg_restore --exit-on-error --single-transaction --dbname="$SPARE" "$1"
}

count_rows() {
    psql --dbname="$1" --tuples-only --no-align --command "
        SELECT table_name || ': ' || (xpath('/row/c/text()', query_to_xml(
            format('SELECT count(*) AS c FROM %I', table_name), false, true, '')))[1]
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        ORDER BY table_name"
}

case "${1:-}" in
every-day)
    while true; do
        # Look at the age of the newest copy, so a restart does not make extra copies.
        if [ -z "$(find . -name '*.dump' -mmin -1440)" ]; then
            make_copy || echo "THE BACKUP FAILED. The app tries again in one hour." >&2
        fi
        sleep 3600 &
        wait $!
    done
    ;;
now)
    make_copy
    ;;
test)
    newest="$(find . -name '*.dump' | sort | tail -n 1)"
    [ -n "$newest" ] || { echo "There is no copy yet." >&2; exit 1; }
    load_into_spare "$newest"
    echo "$newest could be restored. Rows in this copy:"
    count_rows "$SPARE"
    echo
    echo "Rows in the app now (they can be a little higher):"
    count_rows "$DATABASE"
    dropdb --force "$SPARE"
    ;;
restore)
    [ -f "${2:-}" ] || { echo "There is no file with that name in backups/." >&2; exit 1; }
    # The old database is removed only after the copy was loaded without an error.
    load_into_spare "$2"
    dropdb --force "$DATABASE"
    psql --quiet --dbname=postgres --command "ALTER DATABASE $SPARE RENAME TO $DATABASE"
    ;;
*)
    echo "Use: every-day, now, test or restore FILE" >&2
    exit 1
    ;;
esac
