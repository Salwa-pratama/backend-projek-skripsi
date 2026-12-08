"""Business logic toko, inventori, dan nyawa (fase 2C).

Transaksi pembelian memakai row lock pada user_gamification dan ledger
gamification_events kind=purchase untuk idempotensi idempotency_key.
"""

from datetime import timedelta, timezone

from sqlalchemy.exc import IntegrityError

from ...common.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from ...extensions import db
from ...models.base import utcnow
from . import repository

HEART_MAX = 5
HEART_REGEN_MINUTES = 30
XP_BOOST_MINUTES = 15


def _iso_utc(value) -> str | None:
    """Naive UTC dari DB -> ISO 8601 bersufiks Z (tanpa menggeser waktu)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


def _item_detail(item) -> dict:
    return {
        "slug": item.slug,
        "kind": item.kind,
        "title": item.title,
        "description": item.description,
        "price": item.price,
        "icon": item.icon,
        "effect": item.effect,
        "duration_minutes": item.duration_minutes,
    }


def _inventory_detail(item, row) -> dict:
    return {
        "slug": item.slug,
        "kind": item.kind,
        "title": item.title,
        "icon": item.icon,
        "quantity": row.quantity,
        "equipped": bool(row.is_equipped),
        "active_until": row.active_until,
        "acquired_at": row.acquired_at,
        "effect": item.effect,
        "duration_minutes": item.duration_minutes,
    }


def _coins(user_id: int) -> int:
    profile = repository.get_profile(user_id)
    return (profile.coins or 0) if profile else 0


def catalog_payload(user) -> dict:
    inventory = repository.inventory_for(user.id)
    items = []
    for item in repository.list_items(active_only=True):
        row = inventory.get(item.slug)
        quantity = (row.quantity or 0) if row else 0
        items.append(
            {
                **_item_detail(item),
                "owned": row is not None and quantity > 0,
                "quantity": quantity,
                "equipped": bool(row.is_equipped) if row else False,
                "active_until": row.active_until if row else None,
            }
        )
    return {"coins": _coins(user.id), "items": items}


def inventory_payload(user) -> dict:
    items = [
        _inventory_detail(item, row)
        for row, item in repository.inventory_items(user.id)
    ]
    return {"coins": _coins(user.id), "items": items}


def _replay_payload(user_id: int, item) -> dict:
    row = repository.get_inventory(user_id, item.slug)
    # Replay tidak menerapkan efek apa pun, jadi applied selalu null.
    return {
        "ok": True,
        "coins": _coins(user_id),
        "item": {
            "slug": item.slug,
            "quantity": (row.quantity or 0) if row else 0,
        },
        "applied": None,
    }


def _ensure_hearts(user_id: int):
    row = repository.get_hearts(user_id)
    if row is None:
        row = repository.create_hearts(user_id, utcnow())
        db.session.flush()
    return row


def _is_unlimited(row, now) -> bool:
    return bool(row.unlimited_until and row.unlimited_until > now)


def _regen(row, now) -> bool:
    """Tambah nyawa sesuai waktu berjalan; kembalikan True bila berubah."""
    if (row.hearts or 0) >= (row.max_hearts or HEART_MAX):
        return False
    if row.last_refill_at is None:
        row.last_refill_at = now
        return True
    interval = HEART_REGEN_MINUTES * 60
    gained = int((now - row.last_refill_at).total_seconds() // interval)
    if gained <= 0:
        return False
    row.hearts = min(row.max_hearts or HEART_MAX, (row.hearts or 0) + gained)
    if row.hearts >= (row.max_hearts or HEART_MAX):
        row.last_refill_at = now
    else:
        row.last_refill_at = row.last_refill_at + timedelta(
            minutes=HEART_REGEN_MINUTES * gained
        )
    return True


def _hearts_state(user) -> dict:
    now = utcnow()
    row = _ensure_hearts(user.id)
    changed = _regen(row, now)
    unlimited = _is_unlimited(row, now)
    hearts = row.hearts or 0
    max_hearts = row.max_hearts or HEART_MAX
    next_refill = None
    if hearts < max_hearts and not unlimited and row.last_refill_at:
        next_refill = row.last_refill_at + timedelta(minutes=HEART_REGEN_MINUTES)
    payload = {
        "hearts": hearts,
        "max_hearts": max_hearts,
        "next_refill_at": next_refill,
        "unlimited_until": row.unlimited_until if unlimited else None,
    }
    if changed:
        db.session.commit()
    return payload


def hearts_payload(user) -> dict:
    payload = _hearts_state(user)
    db.session.commit()
    return payload


def guard_quest_run(user) -> None:
    """Tolak eksekusi misi saat nyawa habis dan tidak unlimited."""
    payload = _hearts_state(user)
    db.session.commit()
    if payload["hearts"] <= 0 and payload["unlimited_until"] is None:
        next_refill = payload["next_refill_at"]
        raise ForbiddenError(
            "Nyawa kamu habis. Tunggu regen 30 menit atau isi nyawa di toko.",
            code="no_hearts",
            details={
                "hearts": 0,
                "next_refill_at": _iso_utc(next_refill),
            },
        )


def consume_heart(user_id: int) -> int:
    """Kurangi 1 nyawa karena percobaan misi gagal; abaikan saat unlimited."""
    now = utcnow()
    row = _ensure_hearts(user_id)
    _regen(row, now)
    if _is_unlimited(row, now):
        db.session.commit()
        return row.hearts or 0
    if (row.hearts or 0) > 0:
        if (row.hearts or 0) >= (row.max_hearts or HEART_MAX):
            row.last_refill_at = now
        row.hearts = (row.hearts or 0) - 1
    db.session.commit()
    return row.hearts or 0


def purchase(user, item_slug: str, idempotency_key: str) -> dict:
    item = repository.get_item(item_slug)
    if item is None:
        raise NotFoundError(
            "Item tidak ditemukan atau sedang tidak dijual.",
            code="item_not_found",
        )

    ref = f"{item_slug}:{idempotency_key}"
    profile = repository.get_profile(user.id)
    if profile is None:
        profile = repository.create_profile(user.id)
        db.session.flush()
    profile = repository.lock_profile(user.id)

    # Replay key yang sama: tidak ada pemotongan koin kedua.
    if repository.purchase_event_exists(user.id, ref):
        return _replay_payload(user.id, item)

    if not item.is_active:
        raise NotFoundError(
            "Item tidak ditemukan atau sedang tidak dijual.",
            code="item_not_found",
        )

    row = repository.get_inventory(user.id, item_slug)
    if item.kind != "booster" and row is not None and (row.quantity or 0) > 0:
        raise ConflictError(
            "Item ini sudah kamu miliki.",
            code="already_owned",
            details={"item_slug": item_slug},
        )

    coins = profile.coins or 0
    if coins < item.price:
        db.session.rollback()
        raise ConflictError(
            "Koin tidak cukup untuk membeli item ini.",
            code="insufficient_coins",
            details={"coins": coins, "price": item.price},
        )

    if item.effect == "hearts_refill":
        hearts = _ensure_hearts(user.id)
        _regen(hearts, utcnow())
        current_hearts = hearts.hearts or 0
        max_hearts = hearts.max_hearts or HEART_MAX
        if current_hearts >= max_hearts:
            db.session.rollback()
            raise ConflictError(
                "Nyawa kamu masih penuh.",
                code="hearts_full",
                details={
                    "hearts": current_hearts,
                    "max_hearts": max_hearts,
                },
            )

    profile.coins = coins - item.price
    repository.add_purchase_event(user.id, ref, -item.price)

    applied = None
    quantity = 0
    if item.effect == "hearts_refill":
        hearts = _ensure_hearts(user.id)
        hearts.hearts = hearts.max_hearts or HEART_MAX
        hearts.last_refill_at = utcnow()
        applied = "hearts_full"
    elif item.effect == "hearts_unlimited":
        hearts = _ensure_hearts(user.id)
        now = utcnow()
        base = hearts.unlimited_until or now
        if base < now:
            base = now
        hearts.unlimited_until = base + timedelta(
            minutes=item.duration_minutes or 60
        )
        applied = "hearts_unlimited"
    else:
        if row is None:
            row = repository.add_inventory(user.id, item_slug, quantity=1)
        else:
            row.quantity = (row.quantity or 0) + 1
        quantity = row.quantity

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if repository.purchase_event_exists(user.id, ref):
            return _replay_payload(user.id, item)
        raise ConflictError(
            "Item ini sudah kamu miliki.",
            code="already_owned",
            details={"item_slug": item_slug},
        ) from None

    return {
        "ok": True,
        "coins": profile.coins,
        "item": {"slug": item.slug, "quantity": quantity},
        "applied": applied,
    }


def equip(user, item_slug: str) -> dict:
    item = repository.get_item(item_slug, active_only=True)
    if item is None:
        raise NotFoundError(
            "Item tidak ditemukan atau sedang tidak dijual.",
            code="item_not_found",
        )
    if item.kind == "booster":
        raise AppError(
            "Booster tidak bisa di-equip.",
            status_code=400,
            code="cannot_equip",
        )

    row = repository.get_inventory(user.id, item_slug)
    if row is None or (row.quantity or 0) <= 0:
        raise NotFoundError(
            "Kamu belum memiliki item ini.",
            code="not_owned",
        )

    repository.clear_equipped(user.id, item.kind)
    row.is_equipped = True
    db.session.commit()
    return {"ok": True, "equipped": item.slug}


def use(user, item_slug: str) -> dict:
    item = repository.get_item(item_slug, active_only=True)
    if item is None:
        raise NotFoundError(
            "Item tidak ditemukan atau sedang tidak dijual.",
            code="item_not_found",
        )
    if item.effect != "xp_boost":
        raise AppError(
            "Item ini tidak bisa dipakai manual.",
            status_code=400,
            code="cannot_use",
        )

    row = repository.get_inventory(user.id, item_slug)
    if row is None or (row.quantity or 0) <= 0:
        raise ConflictError(
            "Stok item ini habis.",
            code="not_owned",
            details={"item_slug": item_slug},
        )

    row.quantity = (row.quantity or 0) - 1
    now = utcnow()
    row.active_until = now + timedelta(
        minutes=item.duration_minutes or XP_BOOST_MINUTES
    )
    db.session.commit()
    return {
        "ok": True,
        "quantity": row.quantity,
        "active_until": row.active_until,
    }


# --- Efek yang dipakai modul gamifikasi/eksekusi (tanpa commit sendiri) ---


def xp_boost_active(user_id: int) -> bool:
    row = repository.get_inventory(user_id, "xp-potion")
    return bool(row and row.active_until and row.active_until > utcnow())


def consume_streak_freeze(user_id: int) -> bool:
    row = repository.get_inventory(user_id, "streak-freeze")
    if row is None or (row.quantity or 0) <= 0:
        return False
    row.quantity = (row.quantity or 0) - 1
    return True
