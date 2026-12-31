#!/bin/bash
# Prepares a new Ubuntu 24.04 server and starts the app:  sudo deploy/setup.sh
#
# It asks for your keys. They stay on the server, in the file .env, which only the
# administrator can read. It is safe to run this again: it never changes a .env that is
# already there.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "Please use: sudo deploy/setup.sh" >&2; exit 1; }

ask() { # ask NAME "question" [default] ; the typing is hidden for keys
    local value hidden=()
    [[ "$1" == *TOKEN || "$1" == *KEY ]] && hidden=(-s)
    read -r "${hidden[@]}" -p "$2: " value
    [ ${#hidden[@]} = 0 ] || echo
    value="${value:-${3:-}}"
    if [[ "$value" == *"'"* ]]; then
        echo "A value cannot contain the sign '" >&2
        exit 1
    fi
    printf "%s='%s'\n" "$1" "$value" >> .env.new
}

if [ ! -f .env ]; then
    umask 077
    address="$(curl -4 -fsS --max-time 10 https://checkip.amazonaws.com || true)"
    free_address="${address:+$address.sslip.io}"
    {
        echo "# Made by deploy/setup.sh. Never show this file to anyone."
        echo "COMPOSE_FILE=docker-compose.yml:deploy/online.yml"
        echo "SECRET_KEY=$(openssl rand -hex 32)"
        echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)"
        echo "DEMO_EMAIL=demo@example.com"
    } > .env.new
    echo "Press Enter to leave an answer empty. Keys stay hidden while you paste them."
    ask SITE_ADDRESS "Web address of the app [${free_address:-none}]" "$free_address"
    ask JIRA_SITE "Jira site, such as https://name.atlassian.net"
    ask JIRA_EMAIL "Jira email"
    ask JIRA_API_TOKEN "Jira key (the read-only one)"
    ask GITHUB_TOKEN "GitHub key (read-only)"
    ask GEMINI_API_KEY "Gemini key"
    mv .env.new .env
    umask 022
fi

if ! docker compose version > /dev/null 2>&1; then
    apt-get update
    apt-get install --yes docker.io docker-buildx docker-compose-v2
fi

# Extra memory on the disk. It is slow, but it stops a crash when memory is full.
if [ -z "$(swapon --show --noheadings)" ]; then
    fallocate --length 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

docker compose up --build --detach --wait
docker compose exec backend python -m app.manage demo
python3 scripts/load_sample_documents.py
echo
echo "Copy the passwords above now. The app is at:"
grep ^SITE_ADDRESS .env
