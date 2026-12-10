#!/usr/bin/env bash
# Сборка образов из исходников (альтернатива готовым образам из GHCR).
# После сборки docker compose up -d использует локальные образы.
set -euo pipefail
cd "$(dirname "$0")"
# Версия для проверки обновлений: последний тег плюс коммиты после него
# (v1.26.0-3-gabc1234). Без git (архив с GitHub) — версия из имени папки, иначе dev.
APP_VERSION="$(git describe --tags --match 'v[0-9]*' 2>/dev/null \
  || basename "$PWD" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+$' | sed 's/^/v/' \
  || true)"
APP_VERSION="${APP_VERSION:-dev}"
echo "Версия: $APP_VERSION"
docker build --build-arg APP_VERSION="$APP_VERSION" -t ghcr.io/dobriys/filament_tracker/backend:latest ./backend
docker build --build-arg APP_VERSION="$APP_VERSION" -t ghcr.io/dobriys/filament_tracker/frontend:latest ./frontend
echo "✅ Образы собраны. Запуск: docker compose up -d"
