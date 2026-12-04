"""Helper waktu dan base model."""

from datetime import datetime, timezone

from ..extensions import db


def utcnow() -> datetime:
    """Waktu UTC naive, aman untuk MySQL DATETIME dan SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
