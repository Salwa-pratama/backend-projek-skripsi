"""Error domain dan handler global.

Semua error keluar dengan bentuk yang sama:
{"success": false, "error": {"code", "message", "details"}}
"""

import logging

from flask import Flask, jsonify
from werkzeug.exceptions import BadRequest, HTTPException

from ..extensions import jwt

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message=None, *, status_code=None, code=None, details=None):
        super().__init__(message or self.__class__.__name__)
        self.message = message or "Permintaan tidak dapat diproses."
        self.status_code = status_code or self.__class__.status_code
        self.code = code or self.__class__.code
        self.details = details


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UpstreamError(AppError):
    status_code = 502
    code = "upstream_error"


def error_response(code: str, message: str, status: int, details=None):
    payload = {
        "success": False,
        "error": {"code": code, "message": message, "details": details},
    }
    return jsonify(payload), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        if exc.status_code >= 500:
            logger.error("app error: %s", exc.message)
        return error_response(exc.code, exc.message, exc.status_code, exc.details)

    @app.errorhandler(422)
    def handle_validation_error(exc):
        details = getattr(exc, "data", None)
        if isinstance(details, dict):
            details = details.get("messages", details)
            # flask-smorest membungkus error per lokasi: {"json": {"field": [...]}}.
            if isinstance(details, dict):
                for location in ("json", "query", "form", "headers"):
                    value = details.get(location)
                    if isinstance(value, dict):
                        details = value
                        break
        return error_response(
            "validation_error",
            "Data yang dikirim tidak valid.",
            422,
            details,
        )

    @app.errorhandler(BadRequest)
    def handle_bad_request(exc: BadRequest):
        # Werkzeug memberi pesan generik saat body bukan JSON valid; beri petunjuk.
        return error_response(
            "bad_request",
            "Body request bukan JSON yang valid. Periksa koma terakhir, tanda kutip, "
            "dan pastikan header Content-Type: application/json.",
            400,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return error_response(
            exc.name.lower().replace(" ", "_"),
            exc.description,
            exc.code or 500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        logger.exception("unhandled error")
        return error_response(
            "internal_error",
            "Terjadi kesalahan pada server.",
            500,
        )

    # --- JWT ---
    @jwt.unauthorized_loader
    def missing_token(reason):
        return error_response("missing_token", "Token autentikasi diperlukan.", 401)

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return error_response("invalid_token", "Token tidak valid.", 401)

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        return error_response("token_expired", "Token sudah kedaluwarsa.", 401)

    @jwt.revoked_token_loader
    def revoked_token(jwt_header, jwt_payload):
        return error_response("token_revoked", "Token sudah dicabut.", 401)
