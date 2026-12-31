#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
# Stops the old container while keeping the external MeterSphere volumes intact.
docker compose down --remove-orphans || true
docker compose up -d
docker compose ps
