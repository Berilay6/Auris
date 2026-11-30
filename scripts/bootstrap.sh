#!/bin/sh
# AURIS - start the whole system with one command (SCRUM-15, HLD §3.7.1)
#
# 1) Creates .env from .env.example if .env does not exist. An existing .env is
#    never overwritten, so the script is safe to run again.
# 2) Builds the images and starts the 4 services. Compose starts them in the
#    order broker -> backend -> worker -> frontend (depends_on + healthchecks).
#    "--wait" returns only when all services are healthy, or fails.
#
# Usage (Linux, macOS, Git Bash on Windows):
#   sh scripts/bootstrap.sh

set -eu

# Run from the repository root, wherever the script is called from.
cd "$(dirname "$0")/.."

if ! command -v docker >/dev/null 2>&1; then
    echo "Error: docker was not found. Install Docker Desktop or Docker Engine first." >&2
    exit 1
fi

if [ -f .env ]; then
    echo ".env already exists; keeping it."
else
    cp .env.example .env
    echo "Created .env from .env.example."
fi

# The first build installs SUMO and the npm packages, so it can take several
# minutes. The timeout only covers the wait for "healthy" after the build.
docker compose up -d --build --wait --wait-timeout 300
docker compose ps

# Read the published port from .env (tr removes Windows line endings).
port=$(sed -n 's/^AURIS_HTTP_PORT=//p' .env | tr -d '\r' | tail -n 1)
echo "AURIS is running: http://localhost:${port:-8080}"
