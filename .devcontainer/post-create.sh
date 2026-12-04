#!/usr/bin/env bash
set -euo pipefail

echo "[post-create] menunggu database..."
python scripts/wait_for_db.py

echo "[post-create] menjalankan migrasi..."
flask --app wsgi db upgrade

echo "[post-create] seed kurikulum..."
flask --app wsgi seed-corpus

echo "[post-create] selesai."
