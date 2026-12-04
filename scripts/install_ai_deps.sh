#!/usr/bin/env bash
# Pasang dependency AI (torch CPU + sentence-transformers) di container yang
# sedang berjalan. Dipakai kalau devcontainer dibangun dengan target "base".
set -euo pipefail

pip install --retries 10 --timeout 120 torch==2.6.0 \
    --index-url https://download.pytorch.org/whl/cpu
pip install --retries 10 --timeout 120 -r requirements-ai.txt

echo "Dependency AI terpasang. Restart API agar SBERT dimuat."
