"""Router modul toko (katalog, inventori, pembelian, equip, use)."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from ...common.security import current_user
from .controller import equip, get_catalog, get_inventory, purchase, use
from .schema import (
    CatalogSchema,
    EquipResponseSchema,
    InventorySchema,
    ItemRequestSchema,
    PurchaseRequestSchema,
    PurchaseResponseSchema,
    UseResponseSchema,
)

blp = Blueprint(
    "store",
    __name__,
    url_prefix="/store",
    description="Toko: katalog item, inventori, pembelian, equip, dan use",
)


@blp.route("/catalog")
@jwt_required()
@blp.response(200, CatalogSchema)
@blp.doc(security=[{"jwt": []}])
def catalog_view():
    """Katalog item aktif beserta status kepemilikan user."""
    return get_catalog(current_user())


@blp.route("/inventory")
@jwt_required()
@blp.response(200, InventorySchema)
@blp.doc(security=[{"jwt": []}])
def inventory_view():
    """Item yang dimiliki user yang sedang login."""
    return get_inventory(current_user())


@blp.route("/purchase", methods=["POST"])
@jwt_required()
@blp.arguments(PurchaseRequestSchema)
@blp.response(200, PurchaseResponseSchema)
@blp.doc(security=[{"jwt": []}])
def purchase_view(payload):
    """Beli item; `idempotency_key` mencegah pemotongan koin dobel."""
    return purchase(current_user(), payload)


@blp.route("/equip", methods=["POST"])
@jwt_required()
@blp.arguments(ItemRequestSchema)
@blp.response(200, EquipResponseSchema)
@blp.doc(security=[{"jwt": []}])
def equip_view(payload):
    """Pasang satu item kosmetik per jenis."""
    return equip(current_user(), payload)


@blp.route("/use", methods=["POST"])
@jwt_required()
@blp.arguments(ItemRequestSchema)
@blp.response(200, UseResponseSchema)
@blp.doc(security=[{"jwt": []}])
def use_view(payload):
    """Pakai booster manual (saat ini xp-potion)."""
    return use(current_user(), payload)
