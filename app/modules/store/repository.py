"""Akses database modul toko, inventori, dan nyawa."""

from datetime import datetime

from ...extensions import db
from ...models.gamification import GamificationEvent, UserGamification
from ...models.store import StoreItem, UserHearts, UserInventory


def get_item(slug: str, *, active_only: bool = False) -> StoreItem | None:
    item = db.session.get(StoreItem, slug)
    if item is None or (active_only and not item.is_active):
        return None
    return item


def list_items(*, active_only: bool = True) -> list[StoreItem]:
    query = db.select(StoreItem)
    if active_only:
        query = query.where(StoreItem.is_active.is_(True))
    return list(
        db.session.scalars(query.order_by(StoreItem.sort_order, StoreItem.slug)).all()
    )


def get_profile(user_id: int) -> UserGamification | None:
    return db.session.get(UserGamification, user_id)


def create_profile(user_id: int) -> UserGamification:
    profile = UserGamification(user_id=user_id)
    db.session.add(profile)
    return profile


def lock_profile(user_id: int) -> UserGamification:
    """Ambil baris profil dengan row lock (SELECT ... FOR UPDATE)."""
    return db.session.execute(
        db.select(UserGamification)
        .where(UserGamification.user_id == user_id)
        .with_for_update()
    ).scalar_one()


def purchase_event_exists(user_id: int, ref: str) -> bool:
    return (
        db.session.scalars(
            db.select(GamificationEvent.id).where(
                GamificationEvent.user_id == user_id,
                GamificationEvent.kind == "purchase",
                GamificationEvent.ref == ref,
            )
        ).first()
        is not None
    )


def add_purchase_event(user_id: int, ref: str, amount: int) -> GamificationEvent:
    event = GamificationEvent(
        user_id=user_id, kind="purchase", ref=ref, amount=amount
    )
    db.session.add(event)
    return event


def inventory_for(user_id: int) -> dict[str, UserInventory]:
    rows = db.session.scalars(
        db.select(UserInventory).where(UserInventory.user_id == user_id)
    ).all()
    return {row.item_slug: row for row in rows}


def get_inventory(user_id: int, item_slug: str) -> UserInventory | None:
    return db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user_id,
            UserInventory.item_slug == item_slug,
        )
    ).first()


def inventory_items(user_id: int) -> list[tuple[UserInventory, StoreItem]]:
    rows = db.session.execute(
        db.select(UserInventory, StoreItem)
        .join(StoreItem, StoreItem.slug == UserInventory.item_slug)
        .where(
            UserInventory.user_id == user_id,
            UserInventory.quantity > 0,
        )
        .order_by(StoreItem.sort_order, StoreItem.slug)
    ).all()
    return [(row, item) for row, item in rows]


def add_inventory(user_id: int, item_slug: str, quantity: int = 1) -> UserInventory:
    row = UserInventory(
        user_id=user_id, item_slug=item_slug, quantity=quantity
    )
    db.session.add(row)
    return row


def clear_equipped(user_id: int, kind: str) -> None:
    rows = db.session.execute(
        db.select(UserInventory)
        .join(StoreItem, StoreItem.slug == UserInventory.item_slug)
        .where(
            UserInventory.user_id == user_id,
            StoreItem.kind == kind,
            UserInventory.is_equipped.is_(True),
        )
    ).scalars()
    for row in rows:
        row.is_equipped = False


def get_hearts(user_id: int) -> UserHearts | None:
    return db.session.get(UserHearts, user_id)


def create_hearts(user_id: int, last_refill_at: datetime) -> UserHearts:
    row = UserHearts(
        user_id=user_id,
        hearts=5,
        max_hearts=5,
        last_refill_at=last_refill_at,
    )
    db.session.add(row)
    return row
