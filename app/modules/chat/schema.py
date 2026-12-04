"""Schema modul chat."""

from marshmallow import Schema, fields, validate

from ...common.responses import envelope


class SessionCreateSchema(Schema):
    title = fields.String(
        load_default=None,
        validate=validate.Length(max=200),
    )


class MessageCreateSchema(Schema):
    message = fields.String(
        required=True,
        validate=validate.Length(min=1, max=2000),
    )


class SessionSchema(Schema):
    id = fields.Integer()
    title = fields.String()
    created_at = fields.String()
    updated_at = fields.String()
    message_count = fields.Integer()


class SourceSchema(Schema):
    label = fields.String()
    section_title = fields.String()
    chapter_title = fields.String()
    url = fields.String()
    score = fields.Float()


class MessageSchema(Schema):
    id = fields.Integer()
    role = fields.String()
    content = fields.String()
    sources = fields.List(fields.Dict())
    created_at = fields.String()


class ReplySchema(Schema):
    session_id = fields.Integer()
    message_id = fields.Integer()
    answer = fields.String()
    sources = fields.List(fields.Nested(SourceSchema))
    status = fields.String()
    latency_ms = fields.Integer()
    model = fields.String()


SessionEnvelope = envelope("ChatSession", SessionSchema)
SessionListEnvelope = envelope("ChatSessionList", SessionSchema, many=True)
MessageListEnvelope = envelope("ChatMessageList", MessageSchema, many=True)
ReplyEnvelope = envelope("ChatReply", ReplySchema)
