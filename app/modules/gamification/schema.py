"""Schema validasi & serialisasi modul gamifikasi."""

from marshmallow import Schema, fields, validate

from ..store.schema import UTCDateTime


class GamificationDataSchema(Schema):
    focus_xp = fields.Integer()
    python_coins = fields.Integer()
    level = fields.Integer()
    level_title = fields.String()
    daily_streak = fields.Integer()
    badges_unlocked = fields.List(fields.String())


class ProfileSchema(Schema):
    id = fields.Integer()
    nim = fields.String()
    name = fields.String()
    avatar = fields.String()
    gamification = fields.Nested(GamificationDataSchema)


class LeaderboardEntrySchema(Schema):
    rank = fields.Integer()
    nim = fields.String()
    name = fields.String()
    avatar = fields.String()
    focus_xp = fields.Integer()
    python_coins = fields.Integer()
    level = fields.Integer()
    level_title = fields.String()
    daily_streak = fields.Integer()
    badges_count = fields.Integer()


class LeaderboardSchema(Schema):
    leaderboard = fields.List(fields.Nested(LeaderboardEntrySchema))


class LeaderboardQuerySchema(Schema):
    scope = fields.String(
        load_default="weekly",
        validate=validate.OneOf(["weekly", "all"]),
    )


class BadgeSchema(Schema):
    slug = fields.String()
    title = fields.String()
    description = fields.String()
    icon = fields.String()
    tier = fields.String()
    progress = fields.Integer()
    total = fields.Integer()
    unlocked = fields.Boolean()
    unlocked_at = fields.DateTime(allow_none=True)


class BadgeListSchema(Schema):
    badges = fields.List(fields.Nested(BadgeSchema))

class DailyRewardSchema(Schema):
    available = fields.Boolean()
    reward = fields.Integer()
    day_in_cycle = fields.Integer()
    streak = fields.Integer()
    coins = fields.Integer()
    next_claim_at = UTCDateTime()

class DailyRewardClaimSchema(Schema):
    ok = fields.Boolean()
    claimed = fields.Boolean()
    coins_awarded = fields.Integer()
    day_in_cycle = fields.Integer()
    streak = fields.Integer()
    coins = fields.Integer()
    next_claim_at = UTCDateTime()

class ActivityQuerySchema(Schema):
    weeks = fields.Integer(load_default=4, validate=validate.Range(min=1, max=12))

class ActivityDaySchema(Schema):
    date = fields.String()
    count = fields.Integer()

class ActivitySchema(Schema):
    weeks = fields.List(fields.List(fields.Nested(ActivityDaySchema)))

class PeerSchema(Schema):
    name = fields.String()
    level = fields.Integer()
    focus_xp = fields.Integer()
    badges_count = fields.Integer()

class PeersSchema(Schema):
    kelas = fields.String(allow_none=True)
    peers = fields.List(fields.Nested(PeerSchema))

class DailyQuestSchema(Schema):
    slug = fields.String()
    title = fields.String()
    done_today = fields.Boolean()
    passed = fields.Boolean()

class DailyQuestsSchema(Schema):
    quests = fields.List(fields.Nested(DailyQuestSchema))
