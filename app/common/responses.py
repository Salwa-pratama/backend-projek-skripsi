"""Envelope response dan schema pembungkus untuk OpenAPI."""

from marshmallow import Schema, fields


def ok(data=None, meta=None):
    return {"success": True, "data": data, "meta": meta or {}}


def envelope(name: str, data_schema, many: bool = False):
    """Buat Schema envelope dengan nama unik agar komponen OpenAPI tidak bentrok."""
    return type(
        f"{name}Envelope",
        (Schema,),
        {
            "success": fields.Boolean(dump_default=True),
            "data": fields.Nested(data_schema, many=many),
            "meta": fields.Dict(keys=fields.Str(), values=fields.Raw()),
        },
    )


class MetaSchema(Schema):
    page = fields.Integer()
    per_page = fields.Integer()
    total = fields.Integer()
    total_pages = fields.Integer()
