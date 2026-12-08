"""Test modul gamifikasi fase 2A/2B: profil, XP, streak, badge, leaderboard."""

from datetime import timedelta

import pytest

from app.extensions import db
from app.models.base import utcnow
from app.models.gamification import UserBadge, UserGamification
from app.modules.gamification.seed import seed_badges
from app.modules.gamification.service import evaluate_badges, level_for, level_title

PASS_CODE = "alas = 12\ntinggi = 8\nluas = 0.5 * alas * tinggi\nprint(luas)\n"
LOOP_CODE = "total = 0\nfor i in range(6):\n    total += i\nprint(total)\n"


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


def _run(client, headers, code=PASS_CODE, slug="variabel-dan-tipe-data"):
    response = client.post(
        "/execution/run",
        headers=headers,
        json={"code": code, "chapterSlug": slug},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def _badges(client, headers):
    response = client.get("/gamification/badges", headers=headers)
    assert response.status_code == 200, response.get_json()
    return response.get_json()["badges"]


def _badge_map(client, headers):
    return {badge["slug"]: badge for badge in _badges(client, headers)}


@pytest.fixture(autouse=True)
def _badge_catalog(app):
    """Katalog badge di-seed migrasi di DB asli; di SQLite tes di-seed di sini."""
    with app.app_context():
        seed_badges()


def test_level_helpers():
    assert level_for(0) == 1
    assert level_for(99) == 1
    assert level_for(100) == 2
    assert level_for(250) == 3
    assert level_title(1) == "Pemula"
    assert level_title(4) == "Penjelajah"
    assert level_title(5) == "Ahli"


def test_profile_requires_token(client):
    response = client.get("/gamification/profile")
    assert response.status_code == 401
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "missing_token"


def test_profile_defaults_for_new_user(client):
    headers, user = _register(client, name="Rizky Pratama")

    response = client.get("/gamification/profile", headers=headers)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()

    assert body["id"] == user["id"]
    assert body["nim"] == "22123456"
    assert body["name"] == "Rizky Pratama"
    assert body["avatar"] == "RP"
    assert body["gamification"] == {
        "focus_xp": 0,
        "python_coins": 0,
        "level": 1,
        "level_title": "Pemula",
        "daily_streak": 0,
        "badges_unlocked": [],
    }


def test_pass_quest_awards_once(client):
    headers, _ = _register(client)

    first = _run(client, headers)
    assert first["passed"] is True
    assert first["xp_awarded"] == 50
    assert first["coins_awarded"] == 25
    assert first["total_xp"] == 50
    assert first["level"] == 1
    assert first["level_up"] is False

    second = _run(client, headers)
    assert second["passed"] is True
    assert second["xp_awarded"] == 0
    assert second["coins_awarded"] == 0
    assert second["total_xp"] == 50

    profile = client.get("/gamification/profile", headers=headers).get_json()
    assert profile["gamification"]["focus_xp"] == 50
    assert profile["gamification"]["python_coins"] == 25
    assert profile["gamification"]["daily_streak"] == 1


def test_failed_attempt_does_not_award(client):
    headers, _ = _register(client)

    result = _run(client, headers, code="print(1 + 1)\n")
    assert result["passed"] is False
    assert "xp_awarded" not in result

    profile = client.get("/gamification/profile", headers=headers).get_json()
    assert profile["gamification"]["focus_xp"] == 0


def test_second_quest_levels_up(client):
    headers, _ = _register(client)

    _run(client, headers)
    second = _run(client, headers, code=LOOP_CODE, slug="perulangan")

    assert second["xp_awarded"] == 50
    assert second["total_xp"] == 100
    assert second["level"] == 2
    assert second["level_up"] is True


def test_streak_increments_on_next_day(app, client):
    headers, user = _register(client)

    _run(client, headers)
    profile = db.session.get(UserGamification, user["id"])
    profile.last_active_date = utcnow().date() - timedelta(days=1)
    db.session.commit()

    _run(client, headers, code=LOOP_CODE, slug="perulangan")

    profile = client.get("/gamification/profile", headers=headers).get_json()
    assert profile["gamification"]["daily_streak"] == 2

    row = db.session.get(UserGamification, user["id"])
    assert row.longest_streak == 2


def test_leaderboard_orders_by_xp(client):
    headers_a, _ = _register(client, npm="22123456", email="a@example.com", name="Andi")
    headers_b, _ = _register(client, npm="22123457", email="b@example.com", name="Budi")

    _run(client, headers_b)

    response = client.get("/gamification/leaderboard?scope=all", headers=headers_a)
    assert response.status_code == 200, response.get_json()
    board = response.get_json()["leaderboard"]

    assert [entry["name"] for entry in board] == ["Budi", "Andi"]
    assert [entry["rank"] for entry in board] == [1, 2]
    assert board[0]["focus_xp"] == 50
    assert board[0]["badges_count"] == 1
    assert board[0]["avatar"] == "BU"


def test_leaderboard_weekly_scope_and_invalid_scope(client):
    headers, _ = _register(client)
    _run(client, headers)

    weekly = client.get("/gamification/leaderboard?scope=weekly", headers=headers)
    assert weekly.status_code == 200
    assert weekly.get_json()["leaderboard"][0]["focus_xp"] == 50

    invalid = client.get("/gamification/leaderboard?scope=bulanan", headers=headers)
    assert invalid.status_code == 422
    assert invalid.get_json()["success"] is False


def test_badges_requires_token(client):
    response = client.get("/gamification/badges")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "missing_token"


def test_badges_catalog_defaults_locked(client):
    headers, _ = _register(client, name="Rizky Pratama")

    badges = _badges(client, headers)
    by_slug = {badge["slug"]: badge for badge in badges}

    assert [badge["slug"] for badge in badges] == ["first_quest", "streak_7", "level_5"]
    assert by_slug["first_quest"]["total"] == 1
    assert by_slug["streak_7"]["total"] == 7
    assert by_slug["level_5"]["total"] == 5
    assert by_slug["first_quest"]["tier"] == "bronze"
    assert by_slug["streak_7"]["tier"] == "silver"
    assert by_slug["level_5"]["tier"] == "gold"
    for badge in badges:
        assert badge["unlocked"] is False
        assert badge["unlocked_at"] is None
    assert by_slug["first_quest"]["progress"] == 0
    assert by_slug["streak_7"]["progress"] == 0
    assert by_slug["level_5"]["progress"] == 1


def test_first_quest_unlocks_once_and_is_idempotent(app, client):
    headers, user = _register(client)

    _run(client, headers)

    by_slug = _badge_map(client, headers)
    assert by_slug["first_quest"]["unlocked"] is True
    assert by_slug["first_quest"]["progress"] == 1
    assert by_slug["first_quest"]["total"] == 1
    assert by_slug["first_quest"]["unlocked_at"] is not None
    assert by_slug["streak_7"]["unlocked"] is False
    assert by_slug["level_5"]["unlocked"] is False

    # Jalankan misi yang sama lagi dan panggil evaluasi 2x: tetap 1 baris.
    _run(client, headers)
    _badges(client, headers)
    client.get("/gamification/profile", headers=headers)
    evaluate_badges(user["id"])
    evaluate_badges(user["id"])
    rows = db.session.scalars(
        db.select(UserBadge).where(UserBadge.user_id == user["id"])
    ).all()
    assert [row.badge_slug for row in rows] == ["first_quest"]

    # Progres dibatasi total walau misi lulus bertambah.
    _run(client, headers, code=LOOP_CODE, slug="perulangan")
    by_slug = _badge_map(client, headers)
    assert by_slug["first_quest"]["progress"] == 1


def test_streak_7_stays_locked_at_streak_3(app, client):
    headers, user = _register(client)

    _run(client, headers)
    profile = db.session.get(UserGamification, user["id"])
    profile.daily_streak = 3
    profile.longest_streak = 3
    db.session.commit()

    by_slug = _badge_map(client, headers)
    assert by_slug["streak_7"]["unlocked"] is False
    assert by_slug["streak_7"]["progress"] == 3
    assert by_slug["streak_7"]["total"] == 7


def test_level_5_unlocks_with_progress(app, client):
    headers, user = _register(client)
    _run(client, headers)

    by_slug = _badge_map(client, headers)
    assert by_slug["level_5"]["unlocked"] is False
    assert by_slug["level_5"]["progress"] == 1

    profile = db.session.get(UserGamification, user["id"])
    profile.focus_xp = 500
    profile.level = 5
    db.session.commit()

    by_slug = _badge_map(client, headers)
    assert by_slug["level_5"]["unlocked"] is True
    assert by_slug["level_5"]["progress"] == 5
    assert by_slug["level_5"]["total"] == 5


def test_profile_and_leaderboard_reflect_real_badges(client):
    headers, _ = _register(client, name="Siswa Badge")

    profile = client.get("/gamification/profile", headers=headers).get_json()
    assert profile["gamification"]["badges_unlocked"] == []
    board = client.get("/gamification/leaderboard?scope=all", headers=headers).get_json()
    assert board["leaderboard"][0]["badges_count"] == 0

    _run(client, headers)

    profile = client.get("/gamification/profile", headers=headers).get_json()
    assert profile["gamification"]["badges_unlocked"] == ["first_quest"]
    board = client.get("/gamification/leaderboard?scope=all", headers=headers).get_json()
    assert board["leaderboard"][0]["badges_count"] == 1
