"""Schema validasi & serialisasi modul toko/nyawa."""

from datetime import timezone

from marshmallow import Schema, fields, validate


class UTCDateTime(fields.DateTime):
    """Serialisasi datetime sebagai ISO 8601 UTC eksplisit (sufiks Z).

    DB menyimpan naive UTC; tanpa penanda zona browser di WIB membacanya
    sebagai waktu lokal sehingga countdown langsung kedaluwarsa.
    """

    def _serialize(self, value, attr, obj, **kwargs):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)
        return value.isoformat().replace("+00:00", "Z")


class CatalogItemSchema(Schema):
    slug = fields.String()
    kind = fields.String()
    title = fields.String()
    description = fields.String()
    price = fields.Integer()
    icon = fields.String()
    effect = fields.String(allow_none=True)
    duration_minutes = fields.Integer(allow_none=True)
    owned = fields.Boolean()
    quantity = fields.Integer()
    equipped = fields.Boolean()
    active_until = UTCDateTime(allow_none=True)


class CatalogSchema(Schema):
    coins = fields.Integer()
    items = fields.List(fields.Nested(CatalogItemSchema))


class InventoryItemSchema(Schema):
    slug = fields.String()
    kind = fields.String()
    title = fields.String()
    icon = fields.String()
    quantity = fields.Integer()
    equipped = fields.Boolean()
    active_until = UTCDateTime(allow_none=True)
    acquired_at = UTCDateTime(allow_none=True)
    effect = fields.String(allow_none=True)
    duration_minutes = fields.Integer(allow_none=True)


class InventorySchema(Schema):
    coins = fields.Integer()
    items = fields.List(fields.Nested(InventoryItemSchema))


class PurchaseRequestSchema(Schema):
    item_slug = fields.String(
        required=True, validate=validate.Length(min=1, max=60)
    )
    # UUID 36 karakter; batasi agar ref "{slug}:{key}" muat di kolom 120.
    idempotency_key = fields.String(
        required=True, validate=validate.Length(min=1, max=50)
    )


class PurchaseItemSchema(Schema):
    slug = fields.String()
    quantity = fields.Integer()


class PurchaseResponseSchema(Schema):
    ok = fields.Boolean()
    coins = fields.Integer()
    item = fields.Nested(PurchaseItemSchema)
    applied = fields.String(allow_none=True)


class ItemRequestSchema(Schema):
    item_slug = fields.String(
        required=True, validate=validate.Length(min=1, max=60)
    )


class EquipResponseSchema(Schema):
    ok = fields.Boolean()
    equipped = fields.String()


class UseResponseSchema(Schema):
    ok = fields.Boolean()
    quantity = fields.Integer()
    active_until = UTCDateTime(allow_none=True)


class HeartsSchema(Schema):
    hearts = fields.Integer()
    max_hearts = fields.Integer()
    next_refill_at = UTCDateTime(allow_none=True)
    unlimited_until = UTCDateTime(allow_none=True)
