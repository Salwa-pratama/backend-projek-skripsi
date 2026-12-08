"""Akses database modul gamifikasi."""

from datetime import datetime

from sqlalchemy import func

from ...extensions import db
from ...models.gamification import (
    Badge,
    GamificationEvent,
    UserBadge,
    UserGamification,
    UserQuestProgress,
)
from ...models.user import User


def get_profile(user_id: int) -> UserGamification | None:
    return db.session.get(UserGamification, user_id)


def create_profile(user_id: int) -> UserGamification:
    profile = UserGamification(user_id=user_id)
    db.session.add(profile)
    return profile


def get_or_create_profile(user_id: int) -> UserGamification:
    profile = get_profile(user_id)
    if profile is None:
        profile = create_profile(user_id)
        db.session.flush()
    return profile


def get_progress(user_id: int, quest_slug: str) -> UserQuestProgress | None:
    return db.session.scalars(
        db.select(UserQuestProgress).where(
            UserQuestProgress.user_id == user_id,
            UserQuestProgress.quest_slug == quest_slug,
        )
    ).first()


def get_or_create_progress(user_id: int, quest_slug: str) -> UserQuestProgress:
    progress = get_progress(user_id, quest_slug)
    if progress is None:
        progress = UserQuestProgress(user_id=user_id, quest_slug=quest_slug)
        db.session.add(progress)
        db.session.flush()
    return progress


def event_exists(user_id: int, kind: str, ref: str) -> bool:
    return (
        db.session.scalars(
            db.select(GamificationEvent.id).where(
                GamificationEvent.user_id == user_id,
                GamificationEvent.kind == kind,
                GamificationEvent.ref == ref,
            )
        ).first()
        is not None
    )


def add_event(user_id: int, kind: str, ref: str, amount: int) -> GamificationEvent:
    event = GamificationEvent(user_id=user_id, kind=kind, ref=ref, amount=amount)
    db.session.add(event)
    return event


def xp_earned_since(user_id: int, since: datetime) -> int:
    total = db.session.scalar(
        db.select(func.coalesce(func.sum(GamificationEvent.amount), 0)).where(
            GamificationEvent.user_id == user_id,
            GamificationEvent.kind == "quest_xp",
            GamificationEvent.created_at >= since,
        )
    )
    return int(total or 0)


def xp_totals_since(since: datetime) -> dict[int, int]:
    rows = db.session.execute(
        db.select(
            GamificationEvent.user_id,
            func.sum(GamificationEvent.amount),
        )
        .where(
            GamificationEvent.kind == "quest_xp",
            GamificationEvent.created_at >= since,
        )
        .group_by(GamificationEvent.user_id)
    ).all()
    return {user_id: int(total or 0) for user_id, total in rows}


def list_students() -> list[User]:
    return list(
        db.session.scalars(
            db.select(User)
            .where(User.role == "student", User.is_active.is_(True))
            .order_by(User.name, User.id)
        ).all()
    )


def profiles_for(user_ids: list[int]) -> dict[int, UserGamification]:
    if not user_ids:
        return {}
    rows = db.session.scalars(
        db.select(UserGamification).where(UserGamification.user_id.in_(user_ids))
    ).all()
    return {row.user_id: row for row in rows}


def list_badges() -> list[Badge]:
    return list(
        db.session.scalars(
            db.select(Badge).order_by(Badge.sort_order, Badge.slug)
        ).all()
    )


def user_badges_for(user_id: int) -> dict[str, UserBadge]:
    rows = db.session.scalars(
        db.select(UserBadge).where(UserBadge.user_id == user_id)
    ).all()
    return {row.badge_slug: row for row in rows}


def unlocked_slugs(user_id: int) -> list[str]:
    rows = db.session.execute(
        db.select(UserBadge.badge_slug)
        .join(Badge, Badge.slug == UserBadge.badge_slug)
        .where(UserBadge.user_id == user_id)
        .order_by(Badge.sort_order, Badge.slug)
    ).all()
    return [slug for (slug,) in rows]


def badge_counts_for(user_ids: list[int]) -> dict[int, int]:
    if not user_ids:
        return {}
    rows = db.session.execute(
        db.select(UserBadge.user_id, func.count(UserBadge.badge_slug))
        .where(UserBadge.user_id.in_(user_ids))
        .group_by(UserBadge.user_id)
    ).all()
    return {user_id: int(total or 0) for user_id, total in rows}


def passed_quest_count(user_id: int) -> int:
    total = db.session.scalar(
        db.select(func.count(UserQuestProgress.id)).where(
            UserQuestProgress.user_id == user_id,
            UserQuestProgress.status == "passed",
        )
    )
    return int(total or 0)


def add_user_badge(user_id: int, badge_slug: str) -> UserBadge:
    row = UserBadge(user_id=user_id, badge_slug=badge_slug)
    db.session.add(row)
    return row


# --- Fase 2D: daily reward, activity, peers, daily quests ---


def daily_reward_refs(user_id: int, limit: int = 400) -> list[str]:
    """Tanggal-tanggal (ref ISO) klaim daily reward, terbaru dulu."""
    rows = db.session.execute(
        db.select(GamificationEvent.ref)
        .where(
            GamificationEvent.user_id == user_id,
            GamificationEvent.kind == "daily_reward",
        )
        .order_by(GamificationEvent.created_at.desc())
        .limit(limit)
    ).all()
    return [ref for (ref,) in rows]


def activity_counts(user_id: int, start: datetime, end: datetime) -> dict:
    """Jumlah event aktivitas per tanggal UTC dalam satu GROUP BY."""
    day = func.date(GamificationEvent.created_at)
    rows = db.session.execute(
        db.select(day, func.count(GamificationEvent.id))
        .where(
            GamificationEvent.user_id == user_id,
            GamificationEvent.kind.in_(
                ("quest_xp", "quest_coins", "purchase", "daily_reward")
            ),
            GamificationEvent.created_at >= start,
            GamificationEvent.created_at < end,
        )
        .group_by(day)
    ).all()
    return {str(key)[:10]: int(total or 0) for key, total in rows}


def peers_for_class(kelas: str, exclude_user_id: int, limit: int = 5):
    """Teman sekelas (selain diri sendiri), urut XP turun, satu query."""
    xp = func.coalesce(UserGamification.focus_xp, 0)
    return db.session.execute(
        db.select(User, UserGamification)
        .outerjoin(UserGamification, UserGamification.user_id == User.id)
        .where(
            User.kelas == kelas,
            User.id != exclude_user_id,
            User.role == "student",
            User.is_active.is_(True),
        )
        .order_by(xp.desc(), User.name, User.id)
        .limit(limit)
    ).all()


def list_quests():
    from ...models.quest import Quest

    return list(
        db.session.scalars(
            db.select(Quest)
            .where(Quest.is_active.is_(True))
            .order_by(Quest.order_index, Quest.id)
        ).all()
    )


def progress_map(user_id: int) -> dict[str, UserQuestProgress]:
    rows = db.session.scalars(
        db.select(UserQuestProgress).where(UserQuestProgress.user_id == user_id)
    ).all()
    return {row.quest_slug: row for row in rows}


def quest_event_refs_on(user_id: int, day) -> set[str]:
    """Slug misi yang aktivitas XP-nya tercatat pada tanggal UTC tertentu."""
    rows = db.session.execute(
        db.select(func.distinct(GamificationEvent.ref)).where(
            GamificationEvent.user_id == user_id,
            GamificationEvent.kind == "quest_xp",
            func.date(GamificationEvent.created_at) == day.isoformat(),
        )
    ).all()
    return {ref for (ref,) in rows}
