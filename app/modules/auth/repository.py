"""Akses database modul auth."""

from ...extensions import db
from ...models.user import User


def get_by_email(email: str) -> User | None:
    normalized = email.strip().lower()
    return db.session.scalars(db.select(User).where(User.email == normalized)).first()


def get_by_npm(npm: str) -> User | None:
    normalized = npm.strip()
    return db.session.scalars(db.select(User).where(User.npm == normalized)).first()


def get_by_identifier(identifier: str) -> User | None:
    value = identifier.strip()
    if "@" in value:
        return get_by_email(value)
    return get_by_npm(value)


def get_by_id(user_id: int) -> User | None:
    return db.session.get(User, user_id)


def create(
    *,
    npm: str,
    email: str,
    name: str,
    kelas: str,
    password_hash: str,
    role: str = "student",
) -> User:
    user = User(
        npm=npm.strip(),
        email=email.strip().lower(),
        name=name.strip(),
        kelas=kelas.strip(),
        password_hash=password_hash,
        role=role,
    )
    db.session.add(user)
    return user
