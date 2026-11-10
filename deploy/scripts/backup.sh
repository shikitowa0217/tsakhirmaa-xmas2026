#!/usr/bin/env bash
# DB болон байршуулсан файлуудын (ая, зохиол) нөөц.
# Хэрэглээ: ./deploy/scripts/backup.sh      → backups/YYYYmmdd-HHMMSS/
# Cron (өдөр бүр 03:00): 0 3 * * * cd /opt/xmas2026 && ./deploy/scripts/backup.sh >> backups/backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/../.."
ENV_FILE=deploy/.env
# shellcheck source=lib.sh
source deploy/scripts/lib.sh
load_env "$ENV_FILE"
COMPOSE=(docker compose --env-file "$ENV_FILE")

dest="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$dest"

echo "### PostgreSQL dump (серверийн PostgreSQL)..."
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h localhost -p "${POSTGRES_PORT:-5432}" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  --no-owner | gzip > "$dest/db.sql.gz"

echo "### Media (ая, зохиол)..."
"${COMPOSE[@]}" exec -T backend tar -czf - -C /app media > "$dest/media.tar.gz"

# 14 хоногоос хуучин нөөцийг цэвэрлэнэ.
find backups -mindepth 1 -maxdepth 1 -type d -mtime +14 -print0 | xargs -0 -r rm -r --

echo "✓ $dest"
ls -lh "$dest"
