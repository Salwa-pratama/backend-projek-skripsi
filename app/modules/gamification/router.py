"""Router modul gamifikasi (profil + leaderboard)."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from ...common.security import current_user
from ..store.schema import HeartsSchema
from .controller import (
    get_badges,
    get_daily_quests,
    get_daily_reward,
    claim_daily_reward,
    get_activity,
    get_hearts,
    get_leaderboard,
    get_peers,
    get_profile,
)
from .schema import (
    ActivityQuerySchema,
    ActivitySchema,
    BadgeListSchema,
    DailyQuestsSchema,
    DailyRewardClaimSchema,
    DailyRewardSchema,
    LeaderboardQuerySchema,
    LeaderboardSchema,
    PeersSchema,
    ProfileSchema,
)

blp = Blueprint(
    "gamification",
    __name__,
    url_prefix="/gamification",
    description="Gamifikasi: profil XP/koin dan papan peringkat",
)


@blp.route("/profile")
@jwt_required()
@blp.response(200, ProfileSchema)
@blp.doc(security=[{"jwt": []}])
def profile_view():
    """Profil gamifikasi user yang sedang login."""
    return get_profile(current_user())


@blp.route("/leaderboard")
@jwt_required()
@blp.arguments(LeaderboardQuerySchema, location="query")
@blp.response(200, LeaderboardSchema)
@blp.doc(security=[{"jwt": []}])
def leaderboard_view(query):
    """Papan peringkat; `scope=weekly` (7 hari terakhir) atau `all`."""
    return get_leaderboard(query.get("scope", "weekly"))


@blp.route("/badges")
@jwt_required()
@blp.response(200, BadgeListSchema)
@blp.doc(security=[{"jwt": []}])
def badges_view():
    """Katalog badge beserta progres dan status buka user yang login."""
    return get_badges(current_user())


@blp.route("/hearts")
@jwt_required()
@blp.response(200, HeartsSchema)
@blp.doc(security=[{"jwt": []}])
def hearts_view():
    """State nyawa user; regen lazy 1 per 30 menit sampai maksimum."""
    return get_hearts(current_user())

@blp.route("/daily-reward", methods=["GET"])
@jwt_required()
@blp.response(200, DailyRewardSchema)
@blp.doc(security=[{"jwt": []}])
def daily_reward_view():
    """Status klaim hadiah harian (siklus 7 hari, UTC)."""
    return get_daily_reward(current_user())

@blp.route("/daily-reward", methods=["POST"])
@jwt_required()
@blp.response(200, DailyRewardClaimSchema)
@blp.doc(security=[{"jwt": []}])
def daily_reward_claim_view():
    """Klaim hadiah harian; idempoten per tanggal UTC."""
    return claim_daily_reward(current_user())

@blp.route("/activity")
@jwt_required()
@blp.arguments(ActivityQuerySchema, location="query")
@blp.response(200, ActivitySchema)
@blp.doc(security=[{"jwt": []}])
def activity_view(query):
    """Aktivitas per hari (Senin-Minggu), default 4 minggu terakhir."""
    return get_activity(current_user(), query.get("weeks", 4))

@blp.route("/peers")
@jwt_required()
@blp.response(200, PeersSchema)
@blp.doc(security=[{"jwt": []}])
def peers_view():
    """Teman sekelas (kecuali diri sendiri), maks 5, urut XP."""
    return get_peers(current_user())

@blp.route("/daily-quests")
@jwt_required()
@blp.response(200, DailyQuestsSchema)
@blp.doc(security=[{"jwt": []}])
def daily_quests_view():
    """Status misi hari ini: selesai hari ini / sudah pernah lulus."""
    return get_daily_quests(current_user())
