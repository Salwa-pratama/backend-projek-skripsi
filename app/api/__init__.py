"""Registrasi seluruh blueprint API v1 dan health check."""

from flask import Blueprint, current_app, jsonify

from ..extensions import api, db
from ..modules.auth.router import blp as auth_blp
from ..modules.chat.router import blp as chat_blp
from ..modules.corpus_sync.router import blp as admin_corpus_blp
from ..modules.execution.router import blp as execution_blp
from ..modules.feedback.router import blp as feedback_blp
from ..modules.gamification.router import blp as gamification_blp
from ..modules.materi.router import blp as materi_blp
from ..modules.store.router import blp as store_blp

health_bp = Blueprint("health", __name__)


@health_bp.get("/healthz")
def healthz():
    return jsonify({"status": "ok"})


@health_bp.get("/readyz")
def readyz():
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:  # noqa: BLE001
        return jsonify({"status": "unavailable", "database": "down"}), 503

    ai = current_app.extensions.get("ai")
    return jsonify(
        {
            "status": "ok",
            "database": "up",
            "ai": ai.status() if ai else {"enabled": False},
        }
    )


def register_blueprints(app) -> None:
    app.register_blueprint(health_bp)
    for blueprint in (
        auth_blp,
        materi_blp,
        chat_blp,
        feedback_blp,
        admin_corpus_blp,
        execution_blp,
        gamification_blp,
        store_blp,
    ):
        api.register_blueprint(blueprint)
