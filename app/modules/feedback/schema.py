"""Schema modul feedback."""

from marshmallow import Schema, fields, validate

from ...common.responses import envelope


class FeedbackCreateSchema(Schema):
    message_id = fields.Integer(required=True)
    rating = fields.Integer(required=True, validate=validate.Range(min=1, max=5))
    comment = fields.String(
        load_default=None,
        validate=validate.Length(max=1000),
    )


class FeedbackSchema(Schema):
    id = fields.Integer()
    message_id = fields.Integer()
    rating = fields.Integer()
    comment = fields.String()
    created_at = fields.String()


FeedbackEnvelope = envelope("Feedback", FeedbackSchema)
