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
