"""Router admin sinkronisasi corpus."""

from flask import request
from flask_smorest import Blueprint

from ...common.security import roles_required
from .controller import resync

blp = Blueprint(
    "admin_corpus",
    __name__,
    url_prefix="/admin/corpus",
    description="Sinkronisasi materi frontend ke artefak retrieval backend",
)


@blp.route("/resync", methods=["POST"])
@roles_required("admin")
def resync_view():
    """Regenerasi metadata+embeddings, seed DB, dan reload AI (tanpa reset volume).

    Payload opsional: {"slug": "percabangan"} untuk mempersempit laporan/seed
    ke satu bab. Artefak retrieval tetap dibangun penuh.
    """
    slug = None
    try:
        payload = request.get_json(silent=True) or {}
        slug = (payload.get("slug") or "").strip() or None
    except Exception:  # noqa: BLE001
        slug = None
    return resync(apply=True, slug=slug)


@blp.route("/resync/dry-run", methods=["POST"])
@roles_required("admin")
def resync_dry_run_view():
    """Laporan apa yang akan berubah, tanpa menulis apa pun."""
    return resync(apply=False)
