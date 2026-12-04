"""Business logic modul auth."""

from sqlalchemy.exc import IntegrityError

from ...extensions import db
from ...models.user import User
from ...common.errors import ConflictError, UnauthorizedError
from . import repository


def _conflict_from_integrity(exc: IntegrityError) -> ConflictError:
    message = str(exc.orig).lower()
    if "npm" in message:
        return ConflictError("NPM sudah terdaftar.")
    return ConflictError("Email sudah terdaftar.")


def register(*, npm: str, email: str, name: str, kelas: str, password: str) -> User:
    if repository.get_by_npm(npm):
        raise ConflictError("NPM sudah terdaftar.")
    if repository.get_by_email(email):
        raise ConflictError("Email sudah terdaftar.")

    user = repository.create(
        npm=npm,
        email=email,
        name=name,
        kelas=kelas,
        password_hash="",
    )
    user.set_password(password)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise _conflict_from_integrity(exc) from None
    return user


def authenticate(
    *,
    password: str,
    identifier: str | None = None,
    email: str | None = None,
    npm: str | None = None,
) -> User:
    user = None
    if identifier:
        user = repository.get_by_identifier(identifier)
    elif npm:
        user = repository.get_by_npm(npm)
    elif email:
        user = repository.get_by_email(email)

    # Pesan disamakan agar tidak membocorkan akun mana yang terdaftar.
    if user is None or not user.check_password(password):
        raise UnauthorizedError("Email/NPM atau password salah.")
    if not user.is_active:
        raise UnauthorizedError("Akun tidak aktif.")
    return user
