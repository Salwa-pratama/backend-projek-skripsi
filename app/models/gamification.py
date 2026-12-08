"""Model gamifikasi: profil XP/koin, progres misi, dan ledger event.

Semua tabel bersifat aditif; tidak mengubah tabel yang sudah ada.
"""

from ..extensions import db
from .base import TimestampMixin, utcnow


class UserGamification(TimestampMixin, db.Model):
    """Satu baris per mahasiswa: total XP, koin, level, dan streak harian."""

    __tablename__ = "user_gamification"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    focus_xp = db.Column(db.Integer, nullable=False, default=0, index=True)
    coins = db.Column(db.Integer, nullable=False, default=0)
    level = db.Column(db.Integer, nullable=False, default=1)
    daily_streak = db.Column(db.Integer, nullable=False, default=0)
    longest_streak = db.Column(db.Integer, nullable=False, default=0)
    last_active_date = db.Column(db.Date, nullable=True)


class UserQuestProgress(TimestampMixin, db.Model):
    """Progres per misi; unik per (user, quest) supaya aman diulang."""

    __tablename__ = "user_quest_progress"
    __table_args__ = (
        db.UniqueConstraint("user_id", "quest_slug", name="uq_user_quest_progress"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quest_slug = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="in_progress")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    best_passed_at = db.Column(db.DateTime, nullable=True)
    xp_awarded = db.Column(db.Integer, nullable=False, default=0)


class Badge(db.Model):
    """Katalog badge: aturan buka dan tampilan untuk semua user."""

    __tablename__ = "badges"

    slug = db.Column(db.String(60), primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    icon = db.Column(db.String(60), nullable=False, default="emoji_events")
    tier = db.Column(db.String(20), nullable=False, default="bronze")
    rule_kind = db.Column(db.String(40), nullable=False)
    threshold = db.Column(db.Integer, nullable=False, default=1)
    sort_order = db.Column(db.Integer, nullable=False, default=0)


class UserBadge(db.Model):
    """Badge yang sudah terbuka; unik per (user, badge) supaya idempoten."""

    __tablename__ = "user_badges"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    badge_slug = db.Column(
        db.String(60),
        db.ForeignKey("badges.slug", ondelete="CASCADE"),
        primary_key=True,
    )
    unlocked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        db.Index("ix_user_badges_user_id", "user_id"),
    )


class GamificationEvent(db.Model):
    """Ledger pemberian XP/koin.

    Unik per (user, kind, ref) sehingga pemberian XP untuk satu misi
    tidak bisa dobel walau endpoint dijalankan berkali-kali.
    """

    __tablename__ = "gamification_events"
    __table_args__ = (
        db.UniqueConstraint("user_id", "kind", "ref", name="uq_gamification_event"),
        db.Index("ix_gamification_events_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind = db.Column(db.String(40), nullable=False)
    ref = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
