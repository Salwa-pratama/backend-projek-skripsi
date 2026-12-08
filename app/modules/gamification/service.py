"""Business logic modul gamifikasi.

Aturan fase 2A:
- 50 XP dan 25 koin per misi yang lulus, sekali per misi (idempoten).
- 100 XP per level: level = floor(total_xp / 100) + 1.
- Streak harian naik sekali per hari aktif.
- User lama mulai dari 0 XP tanpa backfill.
"""

from datetime import date, datetime, time, timedelta

from sqlalchemy.exc import IntegrityError

from ...common.errors import ValidationError
from ...extensions import db
from ...models.base import utcnow
from . import repository

XP_PER_QUEST = 50
COINS_PER_QUEST = 25
XP_PER_LEVEL = 100

LEVEL_TITLES = (
    (2, "Pemula"),
    (4, "Penjelajah"),
)
DEFAULT_LEVEL_TITLE = "Ahli"

VALID_SCOPES = ("weekly", "all")


def _badge_current(rule_kind: str, profile, passed_quests: int) -> int:
    """Nilai progres sekarang untuk satu aturan badge."""
    if rule_kind == "quest_passed":
        return passed_quests
    if rule_kind == "streak":
        return (profile.daily_streak or 0) if profile else 0
    if rule_kind == "level":
        return (profile.level or 1) if profile else 1
    return 0


def evaluate_badges(user_id: int) -> list[str]:
    """Buka badge yang syaratnya sudah terpenuhi; aman dipanggil berulang.

    Insert memakai PK komposit (user_id, badge_slug); badge yang sudah ada
    dilewati sehingga tidak pernah dobel.
    """
    profile = repository.get_profile(user_id)
    passed_quests = repository.passed_quest_count(user_id)
    catalog = repository.list_badges()
    unlocked = repository.user_badges_for(user_id)

    for badge in catalog:
        if badge.slug in unlocked:
            continue
        current = _badge_current(badge.rule_kind, profile, passed_quests)
        if current >= (badge.threshold or 0):
            repository.add_user_badge(user_id, badge.slug)

    try:
        db.session.commit()
    except IntegrityError:
        # Request bersamaan membuka badge yang sama; baris lain sudah aman.
        db.session.rollback()
    return repository.unlocked_slugs(user_id)


def badges_payload(user) -> dict:
    """Katalog badge + progres & status buka untuk user yang login."""
    profile = ensure_profile(user)
    evaluate_badges(user.id)

    catalog = repository.list_badges()
    unlocked = repository.user_badges_for(user.id)
    passed_quests = repository.passed_quest_count(user.id)

    rows = []
    for badge in catalog:
        total = badge.threshold or 0
        current = _badge_current(badge.rule_kind, profile, passed_quests)
        row = unlocked.get(badge.slug)
        rows.append(
            {
                "slug": badge.slug,
                "title": badge.title,
                "description": badge.description,
                "icon": badge.icon,
                "tier": badge.tier,
                "progress": min(max(current, 0), total),
                "total": total,
                "unlocked": row is not None,
                "unlocked_at": row.unlocked_at if row else None,
            }
        )
    return {"badges": rows}


def level_for(total_xp: int) -> int:
    return max(int(total_xp), 0) // XP_PER_LEVEL + 1


def level_title(level: int) -> str:
    for max_level, title in LEVEL_TITLES:
        if level <= max_level:
            return title
    return DEFAULT_LEVEL_TITLE


def avatar_initials(name: str | None) -> str:
    parts = [part for part in (name or "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


def ensure_profile(user) -> object:
    """Pastikan baris profil ada; buat dengan nilai awal bila belum ada."""
    profile = repository.get_profile(user.id)
    if profile is None:
        profile = repository.create_profile(user.id)
        try:
            db.session.commit()
        except IntegrityError:
            # Dua request bersamaan membuat baris yang sama; pakai yang sudah ada.
            db.session.rollback()
            profile = repository.get_profile(user.id)
    return profile


def _update_streak(profile) -> None:
    today = utcnow().date()
    last = profile.last_active_date
    if last == today:
        return
    if last is not None and last == today - timedelta(days=1):
        profile.daily_streak = (profile.daily_streak or 0) + 1
    elif last is None:
        profile.daily_streak = 1
    else:
        # Lewat lebih dari sehari: pakai streak-freeze bila tersedia.
        from ..store.service import consume_streak_freeze

        if consume_streak_freeze(profile.user_id):
            profile.daily_streak = (profile.daily_streak or 0) + 1
        else:
            profile.daily_streak = 1
    profile.longest_streak = max(profile.longest_streak or 0, profile.daily_streak)
    profile.last_active_date = today


def _no_award(profile) -> dict:
    """Bentuk respons saat misi sudah pernah diberi XP."""
    return {
        "xp_awarded": 0,
        "coins_awarded": 0,
        "total_xp": profile.focus_xp if profile else 0,
        "level": profile.level if profile else 1,
        "level_up": False,
    }


def award_quest_completion(user, quest_slug: str | None) -> dict:
    """Beri XP/koin untuk misi yang lulus, sekali per (user, quest).

    Mengembalikan dict kosong bila slug bukan misi terdaftar, supaya
    endpoint eksekusi tetap bisa dipakai tanpa chapterSlug.
    """
    if not quest_slug:
        return {}

    from ..execution.quests import quest_for

    if quest_for(quest_slug) is None:
        return {}

    profile = repository.get_or_create_profile(user.id)
    progress = repository.get_or_create_progress(user.id, quest_slug)
    progress.attempts = (progress.attempts or 0) + 1
    progress.status = "passed"
    if progress.best_passed_at is None:
        progress.best_passed_at = utcnow()

    if repository.event_exists(user.id, "quest_xp", quest_slug):
        db.session.commit()
        evaluate_badges(user.id)
        return _no_award(profile)

    from ..store.service import xp_boost_active

    xp_amount = XP_PER_QUEST * (2 if xp_boost_active(user.id) else 1)
    old_level = profile.level or 1
    repository.add_event(user.id, "quest_xp", quest_slug, xp_amount)
    repository.add_event(user.id, "quest_coins", quest_slug, COINS_PER_QUEST)
    progress.xp_awarded = (progress.xp_awarded or 0) + xp_amount
    profile.focus_xp = (profile.focus_xp or 0) + xp_amount
    profile.coins = (profile.coins or 0) + COINS_PER_QUEST
    profile.level = level_for(profile.focus_xp)
    _update_streak(profile)

    try:
        db.session.commit()
    except IntegrityError:
        # Ledger unik menangkap pemberian dobel dari request bersamaan.
        db.session.rollback()
        profile = repository.get_profile(user.id)
        evaluate_badges(user.id)
        return _no_award(profile)

    evaluate_badges(user.id)

    return {
        "xp_awarded": xp_amount,
        "coins_awarded": COINS_PER_QUEST,
        "total_xp": profile.focus_xp,
        "level": profile.level,
        "level_up": profile.level > old_level,
    }


def profile_payload(user) -> dict:
    profile = ensure_profile(user)
    evaluate_badges(user.id)
    badges_unlocked = repository.unlocked_slugs(user.id)
    return {
        "id": user.id,
        "nim": user.npm or "",
        "name": user.name,
        "avatar": avatar_initials(user.name),
        "gamification": {
            "focus_xp": profile.focus_xp or 0,
            "python_coins": profile.coins or 0,
            "level": profile.level or 1,
            "level_title": level_title(profile.level or 1),
            "daily_streak": profile.daily_streak or 0,
            "badges_unlocked": badges_unlocked,
        },
    }


def leaderboard_payload(scope: str = "weekly") -> dict:
    if scope not in VALID_SCOPES:
        raise ValidationError(
            "Parameter 'scope' harus 'weekly' atau 'all'.",
            details={"scope": ["Pilih weekly atau all."]},
        )

    students = repository.list_students()
    user_ids = [user.id for user in students]
    profiles = repository.profiles_for(user_ids)
    badge_counts = repository.badge_counts_for(user_ids)

    if scope == "weekly":
        cutoff = utcnow() - timedelta(days=7)
        xp_override = repository.xp_totals_since(cutoff)
    else:
        xp_override = {}

    rows = []
    for user in students:
        profile = profiles.get(user.id)
        if scope == "weekly":
            focus_xp = xp_override.get(user.id, 0)
        else:
            focus_xp = (profile.focus_xp or 0) if profile else 0
        level = profile.level if profile else 1
        rows.append(
            {
                "user_id": user.id,
                "nim": user.npm or "",
                "name": user.name,
                "avatar": avatar_initials(user.name),
                "focus_xp": focus_xp,
                "python_coins": (profile.coins or 0) if profile else 0,
                "level": level or 1,
                "level_title": level_title(level or 1),
                "daily_streak": (profile.daily_streak or 0) if profile else 0,
                "badges_count": badge_counts.get(user.id, 0),
            }
        )

    rows.sort(key=lambda row: (-row["focus_xp"], -row["level"], row["name"].lower(), row["user_id"]))
    leaderboard = []
    for rank, row in enumerate(rows, start=1):
        row.pop("user_id")
        row["rank"] = rank
        leaderboard.append(row)

    return {"leaderboard": leaderboard}


# --- Fase 2D: daily reward, aktivitas, peers, daily quests ---

DAILY_REWARDS = (10, 15, 20, 25, 30, 40, 50)

def _today() -> date:
    return utcnow().date()

def _next_claim_at(today: date) -> datetime:
    return datetime.combine(today + timedelta(days=1), time.min)

def _reward_dates(user_id: int) -> set[date]:
    dates: set[date] = set()
    for ref in repository.daily_reward_refs(user_id):
        try:
            dates.add(date.fromisoformat(ref))
        except ValueError:
            continue
    return dates

def _streak_ending(dates: set[date], end: date) -> int:
    streak = 0
    current = end
    while current in dates:
        streak += 1
        current -= timedelta(days=1)
    return streak

def _cycle_day(streak: int) -> int:
    if streak <= 0:
        return 1
    return ((streak - 1) % len(DAILY_REWARDS)) + 1

def _daily_state(user_id: int, today: date) -> dict:
    dates = _reward_dates(user_id)
    claimed_today = today in dates
    # Streak berjalan: kalau sudah klaim hari ini hitung sampai hari ini,
    # kalau belum berakhir di kemarin.
    anchor = today if claimed_today else today - timedelta(days=1)
    streak = _streak_ending(dates, anchor)
    effective = streak if claimed_today else streak + 1
    day = _cycle_day(effective)
    return {
        "dates": dates,
        "claimed_today": claimed_today,
        "streak": streak,
        "effective": effective,
        "day_in_cycle": day,
        "reward": DAILY_REWARDS[day - 1],
    }

def daily_reward_payload(user) -> dict:
    profile = ensure_profile(user)
    today = _today()
    state = _daily_state(user.id, today)
    return {
        "available": not state["claimed_today"],
        "reward": state["reward"],
        "day_in_cycle": state["day_in_cycle"],
        "streak": state["streak"],
        "coins": profile.coins or 0,
        "next_claim_at": _next_claim_at(today),
    }

def claim_daily_reward(user) -> dict:
    today = _today()
    profile = ensure_profile(user)

    state = _daily_state(user.id, today)
    if state["claimed_today"]:
        return _daily_claim_response(profile, state, claimed=False, awarded=0)

    reward = state["reward"]
    repository.add_event(user.id, "daily_reward", today.isoformat(), reward)
    profile.coins = (profile.coins or 0) + reward
    try:
        db.session.commit()
    except IntegrityError:
        # Replay dari request bersamaan: satu-satunya yang menang menulis.
        db.session.rollback()
        profile = repository.get_profile(user.id)
        state = _daily_state(user.id, today)
        return _daily_claim_response(profile, state, claimed=False, awarded=0)

    state = _daily_state(user.id, today)
    return _daily_claim_response(profile, state, claimed=True, awarded=reward)

def _daily_claim_response(profile, state: dict, *, claimed: bool, awarded: int) -> dict:
    today = _today()
    return {
        "ok": True,
        "claimed": claimed,
        "coins_awarded": awarded,
        "day_in_cycle": state["day_in_cycle"],
        "streak": state["streak"],
        "coins": (profile.coins or 0) if profile else 0,
        "next_claim_at": _next_claim_at(today),
    }

def activity_payload(user, weeks: int = 4) -> dict:
    weeks = max(1, min(int(weeks), 12))
    today = _today()
    this_monday = today - timedelta(days=today.weekday())
    start_monday = this_monday - timedelta(weeks=weeks - 1)
    start = datetime.combine(start_monday, time.min)
    end = start + timedelta(days=weeks * 7)
    counts = repository.activity_counts(user.id, start, end)

    rows = []
    cursor = start_monday
    for _ in range(weeks):
        week = []
        for _ in range(7):
            date_key = cursor.isoformat()
            week.append({"date": date_key, "count": counts.get(date_key, 0)})
            cursor += timedelta(days=1)
        rows.append(week)
    return {"weeks": rows}

def peers_payload(user) -> dict:
    kelas = (user.kelas or "").strip()
    if not kelas:
        return {"kelas": None, "peers": []}

    rows = repository.peers_for_class(kelas, user.id, limit=5)
    badge_counts = repository.badge_counts_for([peer.id for peer, _ in rows])
    peers = []
    for peer, profile in rows:
        peers.append(
            {
                "name": peer.name,
                "level": (profile.level if profile else 1) or 1,
                "focus_xp": (profile.focus_xp if profile else 0) or 0,
                "badges_count": badge_counts.get(peer.id, 0),
            }
        )
    return {"kelas": kelas, "peers": peers}

def daily_quests_payload(user) -> dict:
    today = _today()
    quests = repository.list_quests()
    progress = repository.progress_map(user.id)
    today_refs = repository.quest_event_refs_on(user.id, today)

    rows = []
    for quest in quests:
        entry = progress.get(quest.slug)
        passed = bool(entry and entry.status == "passed")
        done_today = quest.slug in today_refs or bool(
            entry
            and entry.best_passed_at is not None
            and entry.best_passed_at.date() == today
        )
        rows.append(
            {
                "slug": quest.slug,
                "title": quest.title,
                "done_today": done_today,
                "passed": passed,
            }
        )
    return {"quests": rows}
