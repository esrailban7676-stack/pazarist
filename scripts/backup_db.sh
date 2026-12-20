#!/usr/bin/env bash
# Pazarist — MySQL 8.0 / MariaDB 10.4.32 Tarih Damgalı Yedekleme ve Geri Yükleme Betiği
# Hassas bilgileri yalnızca proje kökündeki .env dosyasından okur.
# Kullanım:
#   ./scripts/backup_db.sh
#   ./scripts/backup_db.sh --restore backups/pazarist_20261220_030000.sql

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_ROOT}/.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "HATA: .env dosyası bulunamadı (${ENV_FILE})." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="${DB_NAME:-pazarist_db}"
DB_USER="${DB_USER:-root}"
DB_PASSWORD="${DB_PASSWORD:-}"

export MYSQL_PWD="$DB_PASSWORD"
trap 'unset MYSQL_PWD' EXIT

if [[ "${1:-}" == "--restore" ]]; then
  RESTORE_FILE="${2:-}"
  if [[ -z "$RESTORE_FILE" || ! -f "$RESTORE_FILE" ]]; then
    echo "HATA: Geçerli bir geri yükleme dosyası belirtin (--restore dosya.sql)." >&2
    exit 1
  fi
  echo "Veritabanı geri yükleniyor (${DB_NAME} <- ${RESTORE_FILE})..."
  mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" "$DB_NAME" < "$RESTORE_FILE"
  echo "Geri yükleme başarıyla tamamlandı."
else
  BACKUP_DIR="${PROJECT_ROOT}/backups"
  mkdir -p "$BACKUP_DIR"
  TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
  OUT_FILE="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.sql"

  echo "Veritabanı yedeği alınıyor (${DB_NAME} -> ${OUT_FILE})..."
  mysqldump -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" \
    --single-transaction --routines --triggers --default-character-set=utf8mb4 \
    "$DB_NAME" > "$OUT_FILE"
  echo "Yedekleme tamamlandı: ${OUT_FILE}"
fi
