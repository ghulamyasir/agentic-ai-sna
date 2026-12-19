#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/agentic-db"
DB_NAME="agentic_db"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.sql"

mkdir -p "${BACKUP_DIR}"
chown postgres:postgres "${BACKUP_DIR}"
chmod 750 "${BACKUP_DIR}"

sudo -u postgres pg_dump "${DB_NAME}" > "${OUT_FILE}"
chmod 600 "${OUT_FILE}"

# Keep only the 7 most recent backups
ls -1t "${BACKUP_DIR}/${DB_NAME}_"*.sql 2>/dev/null | tail -n +8 | xargs -r rm -f

echo "Backup saved: ${OUT_FILE} ($(du -h "${OUT_FILE}" | cut -f1))"
ls -lh "${BACKUP_DIR}"
