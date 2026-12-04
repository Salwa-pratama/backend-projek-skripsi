"""Sinkronisasi korpus frontend -> artefak retrieval backend.

Sumber kebenaran materi ada di frontend:
    projek3/frontend/content/corpus/{slug}.json + index.json

Modul ini dipakai oleh CLI (`scripts/sync_corpus.py`), command Flask
(`flask sync-corpus`), dan endpoint admin `POST /admin/corpus/resync`.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CORPUS_DIR = Path(
    "/media/pratama/Data/Other/SELURUH FILE PERKULIAHAN/SKRIPSI/"
    "projek3/frontend/content/corpus"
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


def compute_embeddings(model_dir: Path, texts: list[str]):
    """Hitung embedding SBERT finetuned. Impor berat dilakukan lazy."""
    import numpy as np
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(str(model_dir))
    model.max_seq_length = 256
    vectors = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors)


def sync(
    *,
    corpus_dir: str | Path,
    artifacts_dir: str | Path,
    apply: bool = False,
    embed: bool = True,
    logger=None,
) -> dict:
    """Bangun metadata + embeddings dari korpus frontend.

    Tidak menyentuh database. Pemanggil yang menjalankan seed terpisah.
    """
    log = logger or (lambda *_args, **_kwargs: None)
    corpus_dir = Path(corpus_dir)
    artifacts_dir = Path(artifacts_dir)
    metadata_path = artifacts_dir / "corpus_metadata_v2.json"
    embeddings_path = artifacts_dir / "corpus_embeddings_finetuned.npy"
    model_dir = artifacts_dir / "finetuned_sbert"

    if not corpus_dir.exists():
        raise FileNotFoundError(f"folder korpus tidak ada: {corpus_dir}")

    module = load_card_module()
    cards = module.build_section_cards(corpus_dir)
    documents = build_documents(cards)
    log("info", f"{len(documents)} section dari {corpus_dir}")

    old: list[dict] = []
    if metadata_path.exists():
        old = json.loads(metadata_path.read_text(encoding="utf-8"))

    changes = diff_documents(old, documents)
    log(
        "diff",
        f"sama={changes['same']} berubah={len(changes['changed'])} "
        f"baru={len(changes['added'])} hilang={len(changes['removed'])}",
    )

    summary = {
        "total": len(documents),
        **changes,
        "applied": False,
        "embeddings_updated": False,
        "metadata_path": str(metadata_path),
        "embeddings_path": str(embeddings_path),
    }

    if not changes["added"] and not changes["removed"] and not changes["changed"]:
        summary["status"] = "in_sync"
        return summary

    if not apply:
        summary["status"] = "dry_run"
        return summary

    if metadata_path.exists():
        shutil.copy2(metadata_path, metadata_path.with_suffix(".json.bak"))
    write_atomic(
        metadata_path,
        json.dumps(documents, ensure_ascii=False, indent=2).encode("utf-8"),
    )
    summary["applied"] = True

    if embed:
        if not model_dir.exists():
            raise FileNotFoundError(f"model SBERT tidak ada: {model_dir}")
        import numpy as np

        vectors = compute_embeddings(model_dir, [document["text"] for document in documents])
        tmp = embeddings_path.with_suffix(embeddings_path.suffix + ".tmp")
        with tmp.open("wb") as handle:
            np.save(handle, vectors)
        tmp.replace(embeddings_path)
        summary["embeddings_updated"] = True
        summary["embedding_shape"] = list(vectors.shape)

    summary["status"] = "applied"
    return summary
