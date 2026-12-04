"""Controller resync korpus: artefak retrieval + tabel materi + reload AI."""

import logging
import threading
import time

from flask import current_app

from ...common.errors import AppError
from ...common.responses import ok
from .seed import seed_from_documents
from .service import sync

logger = logging.getLogger(__name__)

_sync_lock = threading.Lock()


def resync(apply: bool = True, slug: str | None = None):
    """Bangun ulang metadata + embeddings, seed DB, lalu reload AI.

    `slug` opsional mempersempit bab yang dilaporkan dan di-seed; artefak
    (metadata + embeddings) tetap dibangun penuh supaya jumlah vektor selalu
    sejajar dengan seluruh section.

    Tidak pernah menyentuh volume MySQL: hanya INSERT/UPDATE baris bab dan
    section lewat ORM, data pengguna lain tetap utuh.
    """
    started = time.perf_counter()
    config = current_app.config

    if not _sync_lock.acquire(blocking=False):
        raise AppError(
            "Sinkronisasi korpus lain sedang berjalan. Coba lagi sebentar.",
            status_code=409,
            code="sync_in_progress",
        )

    try:
        summary = sync(
            corpus_dir=config["CORPUS_SOURCE_DIR"],
            artifacts_dir=config["AI_ARTIFACTS_DIR"],
            apply=apply,
            embed=True,
            logger=lambda level, message: logger.info("corpus-sync [%s] %s", level, message),
        )

        seeded = None
        if apply and summary["status"] == "applied":
            import json
            from pathlib import Path

            corpus = json.loads(
                Path(config["CORPUS_METADATA_PATH"]).read_text(encoding="utf-8")
            )
            seeded = seed_from_documents(corpus)

            # Muat ulang korpus + embeddings di memori proses API.
            pipeline = current_app.extensions.get("ai")
            if pipeline is not None and hasattr(pipeline, "reload"):
                pipeline.reload()

        summary["seeded"] = seeded
        summary["elapsed_ms"] = int((time.perf_counter() - started) * 1000)

        # Laporan ramah frontend (kontrak Budi): ok, regenerated, chapters.
        if slug:
            def _in_scope(label: str) -> bool:
                return label.split("::", 1)[0] == slug
            regenerated = sum(
                1 for label in summary["changed"] + summary["added"] if _in_scope(label)
            )
        else:
            regenerated = len(summary["changed"]) + len(summary["added"])

        response = {
            "ok": summary["status"] in ("applied", "in_sync"),
            "status": summary["status"],
            "regenerated": regenerated,
            "chapters": (seeded or {}).get("chapters", 0),
            "sections": (seeded or {}).get("sections", summary["total"]),
            "changed": summary["changed"],
            "applied": summary["applied"],
            "embedding_updated": summary["embeddings_updated"],
            "elapsed_ms": summary["elapsed_ms"],
        }
        logger.info(
            "corpus resync selesai: status=%s slug=%s elapsed=%dms",
            summary["status"],
            slug or "-",
            summary["elapsed_ms"],
        )
        return ok(response)
    finally:
        _sync_lock.release()
