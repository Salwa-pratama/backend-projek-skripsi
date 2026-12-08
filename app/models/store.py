"""Model toko, inventori, dan nyawa (fase 2C).

Semua tabel aditif; tidak mengubah tabel gamifikasi 2A/2B.
"""

from ..extensions import db
from .base import utcnow


class StoreItem(db.Model):
    """Katalog item toko yang dijual dengan koin."""

    __tablename__ = "store_items"

    slug = db.Column(db.String(60), primary_key=True)
    kind = db.Column(db.String(20), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    price = db.Column(db.Integer, nullable=False, default=0)
    icon = db.Column(db.String(60), nullable=False, default="shopping_bag")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    effect = db.Column(db.String(30), nullable=True)
    duration_minutes = db.Column(db.Integer, nullable=True)


class UserInventory(db.Model):
    """Item yang dimiliki user; unik per (user, item)."""

    __tablename__ = "user_inventory"
    __table_args__ = (
        db.UniqueConstraint("user_id", "item_slug", name="uq_user_inventory"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_slug = db.Column(
        db.String(60),
        db.ForeignKey("store_items.slug", ondelete="CASCADE"),
        nullable=False,
    )
    quantity = db.Column(db.Integer, nullable=False, default=1)
    is_equipped = db.Column(db.Boolean, nullable=False, default=False)
    active_until = db.Column(db.DateTime, nullable=True)
    acquired_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class UserHearts(db.Model):
    """State nyawa user; regen lazy 1 per 30 menit sampai maksimum."""

    __tablename__ = "user_hearts"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    hearts = db.Column(db.Integer, nullable=False, default=5)
    max_hearts = db.Column(db.Integer, nullable=False, default=5)
    last_refill_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    unlimited_until = db.Column(db.DateTime, nullable=True)
