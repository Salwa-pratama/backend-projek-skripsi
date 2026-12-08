"""Schema validasi & serialisasi modul gamifikasi."""

from marshmallow import Schema, fields, validate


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
