"""Router modul eksekusi kode (AST + sandbox)."""

from flask import request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_limiter.util import get_remote_address
from flask_smorest import Blueprint

from ...extensions import limiter
from .controller import run_code


def _rate_key() -> str:
    try:
        identity = get_jwt_identity()
    except Exception:  # noqa: BLE001
        identity = None
    return str(identity) if identity else get_remote_address()


blp = Blueprint(
    "execution",
    __name__,
    url_prefix="/execution",
    description="Eksekusi kode Python mahasiswa di sandbox (AST + runtime)",
)


@blp.route("/run", methods=["POST"])
@jwt_required()
@limiter.limit("30 per minute", key_func=_rate_key)
@blp.doc(security=[{"jwt": []}])
def run_view():
    """Jalankan & nilai kode Python.

    Body: {"code": "...", "chapterSlug": "percabangan" (opsional)}.
    chapterSlug dipakai untuk mengambil requiredNodes & expectedOutputSnippet
    dari backend (bukan dari client).
    """
    payload = request.get_json(silent=True) or {}
    return run_code(payload)
