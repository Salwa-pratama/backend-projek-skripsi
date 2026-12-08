"""Test fase 2D: daily reward bertingkat, activity, peers, dan daily quests."""

from datetime import timedelta

import pytest

from app.extensions import db
from app.models.base import utcnow
from app.models.gamification import GamificationEvent, UserGamification
from app.models.user import User
from app.modules.execution.quests import seed_quests
from app.modules.gamification.seed import seed_badges

PASS_CODE = "alas = 12\ntinggi = 8\nluas = 0.5 * alas * tinggi\nprint(luas)\n"
QUEST_SLUG = "variabel-dan-tipe-data"

@pytest.fixture(autouse=True)
def _catalog(app):
    with app.app_context():
        seed_badges()
        seed_quests()

def _register(client, *, npm="22123456", email=None, name="Siswa", kelas="TI-3A"):
    email = email or f"user{npm}@example.com"
    response = client.post(
        "/auth/register",
        json={
            "npm": npm,
            "email": email,
            "name": name,
            "kelas": kelas,
            "password": "rahasia123",
        },
    )
    assert response.status_code == 201, response.get_json()
    data = response.get_json()["data"]
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]

def _set_profile(user_id, *, coins=0, focus_xp=0, level=1):
    profile = db.session.get(UserGamification, user_id)
    if profile is None:
        profile = UserGamification(user_id=user_id)
        db.session.add(profile)
    profile.coins = coins
    profile.focus_xp = focus_xp
    profile.level = level
    db.session.commit()
    return profile

def _set_xp(user_id, xp):
    return _set_profile(user_id, coins=0, focus_xp=xp, level=xp // 100 + 1)

def _add_reward(user_id, days_ago):
    day = (utcnow() - timedelta(days=days_ago)).date()
    db.session.add(
        GamificationEvent(
            user_id=user_id,
            kind="daily_reward",
            ref=day.isoformat(),
            amount=10,
        )
    )
    db.session.commit()

def _get(client, headers, weeks=None):
    url = "/gamification/activity" + (f"?weeks={weeks}" if weeks else "")
    return client.get(url, headers=headers)

def test_daily_reward_get_initial(client):
    headers, _ = _register(client)
    body = client.get("/gamification/daily-reward", headers=headers).get_json()
    assert body["available"] is True
    assert body["reward"] == 10
    assert body["day_in_cycle"] == 1
    assert body["streak"] == 0
    assert body["coins"] == 0
    assert body["next_claim_at"].endswith("Z")

def test_daily_reward_claim_once_then_replay_zero(client):
    headers, user = _register(client)
    first = client.post("/gamification/daily-reward", headers=headers).get_json()
    assert first == {
        "ok": True,
        "claimed": True,
        "coins_awarded": 10,
        "day_in_cycle": 1,
        "streak": 1,
        "coins": 10,
        "next_claim_at": first["next_claim_at"],
    }
    assert first["next_claim_at"].endswith("Z")

    second = client.post("/gamification/daily-reward", headers=headers).get_json()
    assert second["claimed"] is False
    assert second["coins_awarded"] == 0
    assert second["coins"] == 10
    assert db.session.scalars(
        db.select(GamificationEvent).where(
            GamificationEvent.user_id == user["id"],
            GamificationEvent.kind == "daily_reward",
        )
    ).all().__len__() == 1

def test_daily_reward_streak_day2_higher_reward(client):
    headers, user = _register(client)
    _add_reward(user["id"], days_ago=1)
    _set_profile(user["id"], coins=10)

    get_body = client.get("/gamification/daily-reward", headers=headers).get_json()
    assert get_body["day_in_cycle"] == 2
    assert get_body["reward"] == 15

    post = client.post("/gamification/daily-reward", headers=headers).get_json()
    assert post["claimed"] is True
    assert post["coins_awarded"] == 15
    assert post["streak"] == 2
    assert post["coins"] == 25

def test_daily_reward_gap_resets_to_day1(client):
    headers, user = _register(client)
    _add_reward(user["id"], days_ago=4)
    _add_reward(user["id"], days_ago=3)

    get_body = client.get("/gamification/daily-reward", headers=headers).get_json()
    assert get_body["day_in_cycle"] == 1
    assert get_body["reward"] == 10

    post = client.post("/gamification/daily-reward", headers=headers).get_json()
    assert post["streak"] == 1
    assert post["coins_awarded"] == 10

def test_daily_reward_cycle8_returns_to_10(client):
    headers, user = _register(client)
    for days_ago in range(1, 8):
        _add_reward(user["id"], days_ago=days_ago)

    get_body = client.get("/gamification/daily-reward", headers=headers).get_json()
    assert get_body["day_in_cycle"] == 1
    assert get_body["reward"] == 10

    post = client.post("/gamification/daily-reward", headers=headers).get_json()
    assert post["streak"] == 8
    assert post["day_in_cycle"] == 1
    assert post["coins_awarded"] == 10

def test_activity_returns_4_weeks_monday_to_sunday(client):
    headers, _ = _register(client)
    client.post("/gamification/daily-reward", headers=headers)

    today = utcnow().date()
    this_monday = today - timedelta(days=today.weekday())
    start_monday = this_monday - timedelta(weeks=3)

    body = _get(client, headers, weeks=4).get_json()
    weeks = body["weeks"]
    assert len(weeks) == 4
    assert all(len(week) == 7 for week in weeks)
    assert weeks[0][0]["date"] == start_monday.isoformat()
    last_sunday = start_monday + timedelta(days=4 * 7 - 1)
    assert weeks[-1][-1]["date"] == last_sunday.isoformat()

    flat = [cell for week in weeks for cell in week]
    today_entry = next(cell for cell in flat if cell["date"] == today.isoformat())
    assert today_entry["count"] >= 1

def test_peers_only_same_class_excludes_self_orders_by_xp(client):
    headers_a, user_a = _register(client, npm="22100100", name="Andi", kelas="TI-3A")
    _register(client, npm="22100101", name="Zeta", kelas="TI-3A")
    _register(client, npm="22100102", name="Budi", kelas="TI-3A")
    _register(client, npm="22100103", name="Caca", kelas="TI-3B")
    users = {row.npm: row for row in db.session.query(User).all()}
    _set_xp(users["22100101"].id, 300)
    _set_xp(users["22100102"].id, 150)

    body = client.get("/gamification/peers", headers=headers_a).get_json()
    assert body["kelas"] == "TI-3A"
    names = [peer["name"] for peer in body["peers"]]
    assert "Andi" not in names
    assert names == ["Zeta", "Budi"]
    assert [peer["focus_xp"] for peer in body["peers"]] == [300, 150]

def test_peers_empty_when_no_class(client):
    headers, user = _register(client)
    row = db.session.get(User, user["id"])
    row.kelas = None
    db.session.commit()
    body = client.get("/gamification/peers", headers=headers).get_json()
    assert body == {"kelas": None, "peers": []}

def test_daily_quests_marks_passed_today(client):
    headers, _ = _register(client)
    run = client.post(
        "/execution/run",
        headers=headers,
        json={"code": PASS_CODE, "chapterSlug": QUEST_SLUG},
    )
    assert run.status_code == 200, run.get_json()

    body = client.get("/gamification/daily-quests", headers=headers).get_json()
    quests = {q["slug"]: q for q in body["quests"]}
    assert quests[QUEST_SLUG]["done_today"] is True
    assert quests[QUEST_SLUG]["passed"] is True
    other = [q for s, q in quests.items() if s != QUEST_SLUG][0]
    assert other["passed"] is False
    assert other["done_today"] is False