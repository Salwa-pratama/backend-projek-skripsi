"""Test fase 2C: toko, inventori, equip/use, nyawa, dan efek booster."""

from datetime import timedelta

import pytest

from app.extensions import db
from app.models.base import utcnow
from app.models.gamification import (
    GamificationEvent,
    UserGamification,
    UserQuestProgress,
)
from app.models.store import UserHearts, UserInventory
from app.modules.store.seed import seed_store_items

PASS_CODE = "alas = 12\ntinggi = 8\nluas = 0.5 * alas * tinggi\nprint(luas)\n"
FAIL_CODE = "print(1 + 1)\n"
QUEST_SLUG = "variabel-dan-tipe-data"


@pytest.fixture(autouse=True)
def _store_catalog(app):
    seed_store_items()


def _register(client, *, npm="22123456", email="siswa@example.com", name="Siswa"):
    response = client.post(
        "/auth/register",
        json={
            "npm": npm,
            "email": email,
            "name": name,
            "kelas": "TI-3A",
            "password": "rahasia123",
        },
    )
    assert response.status_code == 201, response.get_json()
    data = response.get_json()["data"]
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def _run(client, headers, code=PASS_CODE, slug=QUEST_SLUG):
    body = {"code": code}
    if slug is not None:
        body["chapterSlug"] = slug
    return client.post("/execution/run", headers=headers, json=body)


def _buy(client, headers, slug, key="key-1"):
    return client.post(
        "/store/purchase",
        headers=headers,
        json={"item_slug": slug, "idempotency_key": key},
    )


def _set_profile(
    user_id,
    *,
    coins=0,
    focus_xp=0,
    level=1,
    daily_streak=0,
    last_active_date=None,
):
    profile = db.session.get(UserGamification, user_id)
    if profile is None:
        profile = UserGamification(user_id=user_id)
        db.session.add(profile)
    profile.coins = coins
    profile.focus_xp = focus_xp
    profile.level = level
    profile.daily_streak = daily_streak
    profile.longest_streak = max(profile.longest_streak or 0, daily_streak)
    profile.last_active_date = last_active_date
    db.session.commit()
    return profile


def _set_hearts(user_id, hearts, *, last_refill_at=None, unlimited_until=None):
    row = db.session.get(UserHearts, user_id)
    if row is None:
        row = UserHearts(user_id=user_id, hearts=hearts, max_hearts=5)
        db.session.add(row)
    row.hearts = hearts
    row.max_hearts = 5
    row.last_refill_at = last_refill_at or utcnow()
    row.unlimited_until = unlimited_until
    db.session.commit()
    return row


def _give_item(user_id, slug, quantity=1, active_until=None):
    row = db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user_id,
            UserInventory.item_slug == slug,
        )
    ).first()
    if row is None:
        row = UserInventory(
            user_id=user_id,
            item_slug=slug,
            quantity=quantity,
            active_until=active_until,
        )
        db.session.add(row)
    else:
        row.quantity = quantity
        row.active_until = active_until
    db.session.commit()
    return row


def _coins(user_id):
    profile = db.session.get(UserGamification, user_id)
    return profile.coins if profile else 0


def _hearts(user_id):
    row = db.session.get(UserHearts, user_id)
    return row.hearts if row else None


def test_catalog_requires_token(client):
    response = client.get("/store/catalog")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "missing_token"


def test_catalog_lists_seeded_items(client):
    headers, _ = _register(client)

    response = client.get("/store/catalog", headers=headers)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["coins"] == 0
    assert len(body["items"]) == 10
    assert [item["slug"] for item in body["items"]][:3] == [
        "dracula-pro",
        "monokai-cyber",
        "matrix-terminal",
    ]
    assert body["items"][0]["price"] == 500
    assert body["items"][0]["owned"] is False
    assert body["items"][0]["quantity"] == 0


def test_catalog_includes_effect_and_duration(client):
    headers, _ = _register(client)

    body = client.get("/store/catalog", headers=headers).get_json()
    items = {item["slug"]: item for item in body["items"]}
    assert items["xp-potion"]["effect"] == "xp_boost"
    assert items["xp-potion"]["duration_minutes"] == 15
    assert items["refill-hearts"]["effect"] == "hearts_refill"
    assert items["refill-hearts"]["duration_minutes"] is None
    assert items["infinite-hearts"]["effect"] == "hearts_unlimited"
    assert items["streak-freeze"]["effect"] == "streak_freeze"


def test_inventory_includes_effect_and_duration(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=500)

    assert _buy(client, headers, "xp-potion").status_code == 200

    body = client.get("/store/inventory", headers=headers).get_json()
    item = next(i for i in body["items"] if i["slug"] == "xp-potion")
    assert item["effect"] == "xp_boost"
    assert item["duration_minutes"] == 15
    assert item["quantity"] == 1


def test_store_datetimes_serialized_as_utc_with_z(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=500)
    _give_item(user["id"], "xp-potion", active_until=utcnow())

    catalog = client.get("/store/catalog", headers=headers).get_json()
    cat_item = next(i for i in catalog["items"] if i["slug"] == "xp-potion")
    assert cat_item["active_until"].endswith("Z")

    inventory = client.get("/store/inventory", headers=headers).get_json()
    inv_item = next(i for i in inventory["items"] if i["slug"] == "xp-potion")
    assert inv_item["active_until"].endswith("Z")
    assert inv_item["acquired_at"].endswith("Z")

    used = client.post(
        "/store/use", headers=headers, json={"item_slug": "xp-potion"}
    )
    assert used.status_code == 200, used.get_json()
    assert used.get_json()["active_until"].endswith("Z")


def test_purchase_success(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=900)

    response = _buy(client, headers, "dracula-pro")
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body == {
        "ok": True,
        "coins": 400,
        "item": {"slug": "dracula-pro", "quantity": 1},
        "applied": None,
    }
    assert _coins(user["id"]) == 400
    row = db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user["id"],
            UserInventory.item_slug == "dracula-pro",
        )
    ).first()
    assert row is not None and row.quantity == 1
    event = db.session.scalars(
        db.select(GamificationEvent).where(
            GamificationEvent.user_id == user["id"],
            GamificationEvent.kind == "purchase",
        )
    ).one()
    assert event.amount == -500
    assert event.ref == "dracula-pro:key-1"


def test_purchase_insufficient_coins_writes_nothing(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=100)

    response = _buy(client, headers, "dracula-pro")
    assert response.status_code == 409
    error = response.get_json()["error"]
    assert error["code"] == "insufficient_coins"
    assert error["details"] == {"coins": 100, "price": 500}

    assert _coins(user["id"]) == 100
    assert db.session.scalars(
        db.select(UserInventory).where(UserInventory.user_id == user["id"])
    ).all() == []
    assert db.session.scalars(
        db.select(GamificationEvent).where(
            GamificationEvent.user_id == user["id"],
            GamificationEvent.kind == "purchase",
        )
    ).all() == []


def test_purchase_replay_same_key_does_not_charge_twice(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=1000)

    first = _buy(client, headers, "xp-potion", key="same-key")
    assert first.status_code == 200
    assert first.get_json()["coins"] == 850

    replay = _buy(client, headers, "xp-potion", key="same-key")
    assert replay.status_code == 200
    assert replay.get_json()["coins"] == 850
    assert replay.get_json()["item"]["quantity"] == 1

    assert _coins(user["id"]) == 850
    events = db.session.scalars(
        db.select(GamificationEvent).where(
            GamificationEvent.user_id == user["id"],
            GamificationEvent.kind == "purchase",
        )
    ).all()
    assert len(events) == 1
    row = db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user["id"],
            UserInventory.item_slug == "xp-potion",
        )
    ).one()
    assert row.quantity == 1


def test_purchase_duplicate_non_booster_rejected(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=2000)

    assert _buy(client, headers, "dracula-pro", key="one").status_code == 200
    response = _buy(client, headers, "dracula-pro", key="two")
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "already_owned"
    assert _coins(user["id"]) == 1500


def test_equip_replaces_item_of_same_kind(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=2000)
    assert _buy(client, headers, "dracula-pro", key="t1").status_code == 200
    assert _buy(client, headers, "monokai-cyber", key="t2").status_code == 200

    first = client.post(
        "/store/equip", headers=headers, json={"item_slug": "dracula-pro"}
    )
    assert first.status_code == 200
    assert first.get_json() == {"ok": True, "equipped": "dracula-pro"}

    second = client.post(
        "/store/equip", headers=headers, json={"item_slug": "monokai-cyber"}
    )
    assert second.status_code == 200
    assert second.get_json()["equipped"] == "monokai-cyber"

    rows = db.session.scalars(
        db.select(UserInventory).where(UserInventory.user_id == user["id"])
    ).all()
    equipped = {row.item_slug: row.is_equipped for row in rows}
    assert equipped == {"dracula-pro": False, "monokai-cyber": True}


def test_booster_cannot_be_equipped(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=500)
    assert _buy(client, headers, "streak-freeze").status_code == 200

    response = client.post(
        "/store/equip", headers=headers, json={"item_slug": "streak-freeze"}
    )
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "cannot_equip"


def test_use_xp_potion_reduces_quantity(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=500)
    assert _buy(client, headers, "xp-potion").status_code == 200

    response = client.post(
        "/store/use", headers=headers, json={"item_slug": "xp-potion"}
    )
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["ok"] is True
    assert body["quantity"] == 0
    assert body["active_until"] is not None
    assert body["active_until"].endswith("Z")

    inventory = client.get("/store/inventory", headers=headers).get_json()
    assert inventory["items"] == []


def test_xp_potion_doubles_quest_xp(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=150)
    assert _buy(client, headers, "xp-potion").status_code == 200
    assert client.post(
        "/store/use", headers=headers, json={"item_slug": "xp-potion"}
    ).status_code == 200

    response = _run(client, headers)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["passed"] is True
    assert body["xp_awarded"] == 100
    assert body["coins_awarded"] == 25
    assert body["total_xp"] == 100
    assert body["level"] == 2


def test_streak_freeze_saves_streak(client):
    headers, user = _register(client)
    _set_profile(
        user["id"],
        daily_streak=4,
        last_active_date=utcnow().date() - timedelta(days=3),
    )
    _give_item(user["id"], "streak-freeze", quantity=1)

    response = _run(client, headers)
    assert response.get_json()["passed"] is True

    profile = db.session.get(UserGamification, user["id"])
    assert profile.daily_streak == 5
    freeze = db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user["id"],
            UserInventory.item_slug == "streak-freeze",
        )
    ).one()
    assert freeze.quantity == 0


def test_failed_quest_loses_one_heart(client):
    headers, user = _register(client)
    _set_hearts(user["id"], 5)

    response = _run(client, headers, code=FAIL_CODE)
    assert response.status_code == 200
    assert response.get_json()["passed"] is False
    assert _hearts(user["id"]) == 4


def test_zero_hearts_blocks_quest_run(client):
    headers, user = _register(client)
    _set_hearts(user["id"], 0, last_refill_at=utcnow())

    response = _run(client, headers)
    assert response.status_code == 403
    error = response.get_json()["error"]
    assert error["code"] == "no_hearts"
    next_refill = error["details"]["next_refill_at"]
    assert isinstance(next_refill, str)
    assert next_refill.endswith("Z")
    assert db.session.scalars(
        db.select(UserQuestProgress).where(UserQuestProgress.user_id == user["id"])
    ).all() == []


def test_hearts_regenerate_after_30_minutes(client):
    headers, user = _register(client)
    _set_hearts(
        user["id"],
        3,
        last_refill_at=utcnow() - timedelta(minutes=31),
    )

    response = client.get("/gamification/hearts", headers=headers)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["hearts"] == 4
    assert body["max_hearts"] == 5
    assert body["next_refill_at"] is not None
    assert body["next_refill_at"].endswith("Z")
    assert _hearts(user["id"]) == 4


def test_refill_hearts_purchase_fills_to_max(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=350)
    _set_hearts(user["id"], 1)

    response = _buy(client, headers, "refill-hearts")
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["applied"] == "hearts_full"
    assert body["coins"] == 0
    assert _hearts(user["id"]) == 5
    assert db.session.scalars(
        db.select(UserInventory).where(
            UserInventory.user_id == user["id"],
            UserInventory.item_slug == "refill-hearts",
        )
    ).all() == []

    replay = _buy(client, headers, "refill-hearts")
    assert replay.status_code == 200
    assert replay.get_json()["coins"] == 0
    assert replay.get_json()["applied"] is None


def test_refill_hearts_when_full_is_rejected_without_charge(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=350)
    _set_hearts(user["id"], 5)

    response = _buy(client, headers, "refill-hearts")
    assert response.status_code == 409, response.get_json()
    body = response.get_json()
    assert body["error"]["code"] == "hearts_full"
    assert body["error"]["message"] == "Nyawa kamu masih penuh."
    assert _coins(user["id"]) == 350
    assert _hearts(user["id"]) == 5
    assert db.session.scalars(
        db.select(GamificationEvent).where(
            GamificationEvent.user_id == user["id"],
            GamificationEvent.kind == "purchase",
        )
    ).all() == []


def test_infinite_hearts_prevents_heart_loss_and_extends(client):
    headers, user = _register(client)
    _set_profile(user["id"], coins=900)
    _set_hearts(user["id"], 5)

    first = _buy(client, headers, "infinite-hearts", key="inf-1")
    assert first.status_code == 200
    assert first.get_json()["applied"] == "hearts_unlimited"
    hearts = client.get("/gamification/hearts", headers=headers).get_json()
    assert hearts["unlimited_until"] is not None
    assert hearts["unlimited_until"].endswith("Z")

    _run(client, headers, code=FAIL_CODE)
    _run(client, headers, code=FAIL_CODE)
    assert _hearts(user["id"]) == 5

    second = _buy(client, headers, "infinite-hearts", key="inf-2")
    assert second.status_code == 200
    extended = client.get("/gamification/hearts", headers=headers).get_json()
    assert extended["unlimited_until"] > hearts["unlimited_until"]


def test_store_data_is_isolated_per_user(client):
    headers_a, user_a = _register(
        client, npm="22123456", email="a@example.com", name="Andi"
    )
    headers_b, user_b = _register(
        client, npm="22123457", email="b@example.com", name="Budi"
    )
    _set_profile(user_a["id"], coins=1000)

    assert _buy(client, headers_a, "dracula-pro").status_code == 200

    catalog_b = client.get("/store/catalog", headers=headers_b).get_json()
    item = next(i for i in catalog_b["items"] if i["slug"] == "dracula-pro")
    assert catalog_b["coins"] == 0
    assert item["owned"] is False
    assert item["quantity"] == 0
    assert client.get("/store/inventory", headers=headers_b).get_json()["items"] == []

    equip_b = client.post(
        "/store/equip", headers=headers_b, json={"item_slug": "dracula-pro"}
    )
    assert equip_b.status_code == 404
    assert equip_b.get_json()["error"]["code"] == "not_owned"


def test_purchase_unknown_item_returns_404(client):
    headers, _ = _register(client)
    response = _buy(client, headers, "item-yang-tidak-ada")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "item_not_found"


def test_run_without_chapter_slug_does_not_consume_heart(client):
    headers, user = _register(client)
    _set_hearts(user["id"], 5)

    response = _run(client, headers, code="print(1 / 0)\n", slug=None)
    assert response.status_code == 200
    assert response.get_json()["passed"] is False
    assert _hearts(user["id"]) == 5
