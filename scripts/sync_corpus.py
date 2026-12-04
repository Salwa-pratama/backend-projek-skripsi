#!/usr/bin/env python3
"""Sinkronkan korpus frontend -> artefak retrieval backend.

Sumber kebenaran materi ada di frontend:
    projek3/frontend/content/corpus/{slug}.json + index.json

Skrip ini:
1. Membangun ulang section card dari file frontend (logika sama dengan training).
2. Menulis ulang corpus_metadata_v2.json (backup .bak).
3. Menghitung ulang corpus_embeddings_finetuned.npy dengan model finetuned yang ada.
4. (opsional) menjalankan seed database.

Contoh:
    python scripts/sync_corpus.py                 # dry-run, hanya laporan
    python scripts/sync_corpus.py --apply         # tulis metadata + embeddings
    python scripts/sync_corpus.py --apply --no-embed
    python scripts/sync_corpus.py --corpus-dir /path/ke/corpus --apply

Setelah --apply, jalankan seed DB:
    flask --app wsgi seed-corpus
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS_DIR = Path(
    os.getenv(
        "CORPUS_SOURCE_DIR",
        "/media/pratama/Data/Other/SELURUH FILE PERKULIAHAN/SKRIPSI/"
        "projek3/frontend/content/corpus",
    )
)
DEFAULT_ARTIFACTS_DIR = ROOT / "training_model" / "output_artifacts"


def load_card_module():
    """Muat pipeline/corpus.py tanpa memicu pipeline/__init__ (butuh matplotlib)."""
    path = ROOT / "training_model" / "pipeline" / "corpus.py"
    spec = importlib.util.spec_from_file_location("_corpus_cards", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"tidak bisa memuat {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_documents(cards: list[dict]) -> list[dict]:
    """Bentuk dokumen yang sama dengan train.py::build_documents."""
    documents = []
    for card in cards:
        documents.append(
            {
                "label": card["label"],
                "chapter_slug": card["chapter_slug"],
                "chapter_title": card["chapter_title"],
                "chapter_order": card["chapter_order"],
                "section_id": card["section_id"],
                "section_title": card["section_title"],
                "url": card["section_url"],
                "doc_url": card["doc_url"],
                "text": card["card_text"],
            }
        )
    return documents


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def diff_documents(old: list[dict], new: list[dict]) -> dict:
    old_map = {item["label"]: item for item in old}
    new_map = {item["label"]: item for item in new}

    added = sorted(set(new_map) - set(old_map))
    removed = sorted(set(old_map) - set(new_map))
    changed = sorted(
        label
        for label in set(old_map) & set(new_map)
        if digest(old_map[label].get("text", "")) != digest(new_map[label].get("text", ""))
    )
    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "same": len(set(old_map) & set(new_map)) - len(changed),
    }


def write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", default=str(DEFAULT_CORPUS_DIR))
    parser.add_argument("--artifacts-dir", default=str(DEFAULT_ARTIFACTS_DIR))
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    parser.add_argument("--no-embed", action="store_true", help="lewati hitung ulang embeddings")
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    artifacts_dir = Path(args.artifacts_dir)
    metadata_path = artifacts_dir / "corpus_metadata_v2.json"
    embeddings_path = artifacts_dir / "corpus_embeddings_finetuned.npy"
    model_dir = artifacts_dir / "finetuned_sbert"

    if not corpus_dir.exists():
        print(f"[error] folder korpus tidak ada: {corpus_dir}")
        return 2

    module = load_card_module()
    cards = module.build_section_cards(corpus_dir)
    documents = build_documents(cards)
    print(f"[info] {len(documents)} section dari {corpus_dir}")

    old: list[dict] = []
    if metadata_path.exists():
        old = json.loads(metadata_path.read_text(encoding="utf-8"))

    changes = diff_documents(old, documents)
    print(f"[diff] sama={changes['same']} berubah={len(changes['changed'])} "
          f"baru={len(changes['added'])} hilang={len(changes['removed'])}")
    for label in changes["added"]:
        print(f"  + {label}")
    for label in changes["removed"]:
        print(f"  - {label} (masih ada di DB sampai dihapus manual)")
    for label in changes["changed"]:
        print(f"  ~ {label}")

    if not changes["added"] and not changes["removed"] and not changes["changed"]:
        print("[ok] artefak sudah sinkron, tidak ada yang perlu ditulis")
        return 0

    if not args.apply:
        print("[dry-run] tidak ada file yang ditulis. Tambahkan --apply untuk menerapkan.")
        return 0

    if metadata_path.exists():
        shutil.copy2(metadata_path, metadata_path.with_suffix(".json.bak"))
    write_atomic(
        metadata_path,
        json.dumps(documents, ensure_ascii=False, indent=2).encode("utf-8"),
    )
    print(f"[write] {metadata_path}")

    if not args.no_embed:
        if not model_dir.exists():
            print(f"[error] model tidak ada: {model_dir}")
            return 3
        import numpy as np
        from sentence_transformers import SentenceTransformer

        print("[embed] memuat model finetuned...")
        model = SentenceTransformer(str(model_dir))
        model.max_seq_length = 256
        vectors = model.encode(
            [document["text"] for document in documents],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        np.save(embeddings_path, np.asarray(vectors))
        print(f"[write] {embeddings_path} shape={vectors.shape}")

    print("[next] jalankan: flask --app wsgi seed-corpus")
    return 0


if __name__ == "__main__":
    sys.exit(main())
