"""Helper autentikasi dan otorisasi berbasis peran."""

from functools import wraps

from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import db
from .errors import ForbiddenError, UnauthorizedError


def current_user():
    from ..models.user import User

    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        raise UnauthorizedError("Identitas token tidak valid.") from None

    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Akun tidak ditemukan atau tidak aktif.")
    return user


def roles_required(*roles: str):
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = current_user()
            if user.role not in roles:
                raise ForbiddenError("Kamu tidak punya akses ke resource ini.")
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def auth_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)

    return wrapper
