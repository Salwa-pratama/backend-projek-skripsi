"""Router modul gamifikasi (profil + leaderboard)."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from ...common.security import current_user
from ..store.schema import HeartsSchema
from .controller import get_badges, get_hearts, get_leaderboard, get_profile
from .schema import (
    BadgeListSchema,
    LeaderboardQuerySchema,
    LeaderboardSchema,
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
