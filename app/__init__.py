"""Application factory."""

import os

from flask import Flask

from .cli import register_cli
from .common.errors import register_error_handlers
from .common.logging import configure_logging
from .config import get_config, validate_production
from .extensions import api as api_ext
from .extensions import bcrypt, cors, db, jwt, limiter, migrate


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

    if app.config["ENV_NAME"] == "production":
        validate_production(app.config)

    os.makedirs(app.instance_path, exist_ok=True)
    app.json.ensure_ascii = False

    configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
    )
    limiter.init_app(app)
    api_ext.init_app(app)

    # Skema keamanan JWT untuk Swagger UI.
    try:
        api_ext.spec.components.security_scheme(
            "jwt",
            {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
        )
    except AttributeError:  # pragma: no cover - kompatibilitas versi
        pass

    register_error_handlers(app)

    # Import model agar Alembic autogenerate melihat seluruh tabel.
    from . import models  # noqa: F401

    from .api import register_blueprints

    register_blueprints(app)

    from .modules.ai.pipeline import AIPipeline

    app.extensions["ai"] = AIPipeline.from_config(app.config)

    register_cli(app)
    return app
