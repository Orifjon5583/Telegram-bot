#!/usr/bin/env bash
set -euo pipefail

# SQLite ma'lumotlar bazasini xavfsiz (online) zaxiralash skripti
# Har kecha 03:00 da cron orqali avtomatik ishlaydi, 14 kundan eski nusxalar o'chiriladi.

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DB_FILE="${APP_DIR}/database/anonim_bot.db"
BACKUP_DIR="${APP_DIR}/backups"
PYTHON_BIN="${APP_DIR}/.venv/bin/python"
DATE_STR="$(date +'%Y-%m-%d_%H-%M-%S')"
BACKUP_RAW="${BACKUP_DIR}/anonim_bot_${DATE_STR}.db"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

if [[ ! -f "${DB_FILE}" ]]; then
    echo "[BACKUP] Baza topilmadi: ${DB_FILE}"
    exit 0
fi

if [[ ! -x "${PYTHON_BIN}" ]]; then
    PYTHON_BIN="$(command -v python3)"
fi

# SQLite online backup API (bot ishlab turgan paytda ham bazani buzmasdan nusxalaydi)
"${PYTHON_BIN}" -c "
import sqlite3
src = sqlite3.connect('${DB_FILE}')
dst = sqlite3.connect('${BACKUP_RAW}')
with dst:
    src.backup(dst)
dst.close()
src.close()
"

gzip -f "${BACKUP_RAW}"
chmod 600 "${BACKUP_RAW}.gz"

# 14 kundan eski zaxira nusxalarni tozalash
find "${BACKUP_DIR}" -type f -name "anonim_bot_*.db.gz" -mtime +14 -delete

echo "[BACKUP] Muvaffaqiyatli saqlandi: ${BACKUP_RAW}.gz"
