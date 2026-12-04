#!/usr/bin/env python3
"""Sinkronkan korpus frontend -> artefak retrieval backend.

Sumber kebenaran materi ada di frontend:
    projek3/frontend/content/corpus/{slug}.json + index.json

Skrip ini:
1. Membangun ulang section card dari file frontend.
2. Menulis ulang corpus_metadata_v2.json (backup .bak).
3. Menghitung ulang corpus_embeddings_finetuned.npy dengan model finetuned.
4. (opsional, lewat Flask) seed database tanpa mereset volume MySQL.

Contoh:
    python scripts/sync_corpus.py                 # dry-run, hanya laporan
    python scripts/sync_corpus.py --apply         # tulis metadata + embeddings
    python scripts/sync_corpus.py --apply --no-embed
    flask --app wsgi sync-corpus --apply          # sekaligus seed DB

Atau lewat API (admin):
    POST /admin/corpus/resync
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.modules.corpus_sync.service import (  # noqa: E402
    DEFAULT_ARTIFACTS_DIR,
    DEFAULT_CORPUS_DIR,
    sync,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", default=str(DEFAULT_CORPUS_DIR))
    parser.add_argument("--artifacts-dir", default=str(DEFAULT_ARTIFACTS_DIR))
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    parser.add_argument("--no-embed", action="store_true", help="lewati hitung ulang embeddings")
    args = parser.parse_args()

    summary = sync(
        corpus_dir=args.corpus_dir,
        artifacts_dir=args.artifacts_dir,
        apply=args.apply,
        embed=not args.no_embed,
        logger=lambda level, message: print(f"[{level}] {message}"),
    )

    for label in summary["added"]:
        print(f"  + {label}")
    for label in summary["removed"]:
        print(f"  - {label} (masih ada di DB sampai dihapus manual)")
    for label in summary["changed"]:
        print(f"  ~ {label}")

    if summary["status"] == "in_sync":
        print("[ok] artefak sudah sinkron, tidak ada yang perlu ditulis")
        return 0

    if summary["status"] == "dry_run":
        print("[dry-run] tidak ada file yang ditulis. Tambahkan --apply untuk menerapkan.")
        return 0

    if summary["embeddings_updated"]:
        print(f"[write] {summary['embeddings_path']} shape={summary['embedding_shape']}")
    print("[next] jalankan: flask --app wsgi seed-corpus")
    return 0


if __name__ == "__main__":
    sys.exit(main())
