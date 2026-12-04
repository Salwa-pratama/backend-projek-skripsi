"""Controller modul auth: bentuk response, tanpa akses ORM langsung."""

from datetime import timedelta

from flask import current_app
from flask_jwt_extended import create_access_token, create_refresh_token, get_jwt_identity

from ...common.errors import UnauthorizedError
from ...common.responses import ok
from ...common.security import current_user
from . import repository, service
from .schema import LoginSchema, RegisterSchema


def _serialize_user(user) -> dict:
    return {
        "id": user.id,
        "npm": user.npm,
        "email": user.email,
        "name": user.name,
        "kelas": user.kelas,
        "role": user.role,
        "created_at": user.created_at.isoformat(),
    }


def _serialize_token(user) -> dict:
    access_lifetime = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    expires_in = int(access_lifetime.total_seconds()) if isinstance(access_lifetime, timedelta) else 900
    claims = {"role": user.role}
    return {
        "access_token": create_access_token(identity=str(user.id), additional_claims=claims),
        "refresh_token": create_refresh_token(identity=str(user.id)),
        "token_type": "Bearer",
        "expires_in": expires_in,
        "user": _serialize_user(user),
    }


def register(payload: dict):
    data = RegisterSchema().load(payload)
    user = service.register(**data)
    return ok(_serialize_token(user))


def login(payload: dict):
    data = LoginSchema().load(payload)
    user = service.authenticate(**data)
    return ok(_serialize_token(user))


def refresh():
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        raise UnauthorizedError("Identitas token tidak valid.") from None

    user = repository.get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Akun tidak ditemukan atau tidak aktif.")

    access_lifetime = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    expires_in = int(access_lifetime.total_seconds()) if isinstance(access_lifetime, timedelta) else 900
    return ok(
        {
            "access_token": create_access_token(
                identity=str(user.id),
                additional_claims={"role": user.role},
            ),
            "token_type": "Bearer",
            "expires_in": expires_in,
        }
    )


def me():
    return ok(_serialize_user(current_user()))
