"""Schema modul materi."""

from marshmallow import Schema, fields

from ...common.responses import envelope


class SectionSchema(Schema):
    id = fields.Integer()
    label = fields.String()
    section_slug = fields.String()
    chapter_slug = fields.String()
    chapter_title = fields.String()
    title = fields.String()
    url = fields.String()
    order_index = fields.Integer()


class SectionDetailSchema(SectionSchema):
    body = fields.String()


class ChapterSchema(Schema):
    id = fields.Integer()
    slug = fields.String()
    title = fields.String()
    description = fields.String()
    order_index = fields.Integer()
    section_count = fields.Integer()
    sections = fields.List(fields.Nested(SectionSchema))


ChapterListEnvelope = envelope("ChapterList", ChapterSchema, many=True)
ChapterDetailEnvelope = envelope("ChapterDetail", ChapterSchema)
SectionEnvelope = envelope("Section", SectionDetailSchema)
