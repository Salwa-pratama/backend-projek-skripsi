"""Logging terstruktur sederhana + request id."""

import logging
import time
import uuid

from flask import Flask, g, request


def configure_logging(app: Flask) -> None:
    logging.basicConfig(
        level=app.config.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    @app.before_request
    def start_timer():
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        g.started_at = time.perf_counter()

    @app.after_request
    def log_request(response):
        duration_ms = (time.perf_counter() - getattr(g, "started_at", time.perf_counter())) * 1000
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        if request.path not in {"/healthz", "/readyz"}:
            app.logger.info(
                "%s %s -> %s %.1fms rid=%s",
                request.method,
                request.path,
                response.status_code,
                duration_ms,
                getattr(g, "request_id", "-"),
            )
        return response
