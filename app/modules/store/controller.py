"""Controller modul toko: validasi sudah di schema, bentuk response di sini."""

from . import service


def get_catalog(user) -> dict:
    return service.catalog_payload(user)


def get_inventory(user) -> dict:
    return service.inventory_payload(user)


def purchase(user, payload: dict) -> dict:
    return service.purchase(
        user,
        payload["item_slug"],
        payload["idempotency_key"],
    )


def equip(user, payload: dict) -> dict:
    return service.equip(user, payload["item_slug"])


def use(user, payload: dict) -> dict:
    return service.use(user, payload["item_slug"])
