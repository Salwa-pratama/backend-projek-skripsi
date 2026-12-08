"""Katalog item toko fase 2C dan seed idempotennya.

Slug adalah ID yang sudah dipakai frontend dan tidak boleh diubah.
"""

from ...extensions import db
from ...models.store import StoreItem

STORE_ITEMS = (
    {
        "slug": "dracula-pro",
        "kind": "theme",
        "title": "Dracula Cyber Pro",
        "description": "Palet ungu gelap misterius dengan kontras sintaks neon tajam.",
        "price": 500,
        "icon": "palette",
        "sort_order": 1,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "monokai-cyber",
        "kind": "theme",
        "title": "Monokai Vivid Retro",
        "description": "Warna klasik programmer: latar arang dengan aksen kuning dan hijau limau.",
        "price": 450,
        "icon": "palette",
        "sort_order": 2,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "matrix-terminal",
        "kind": "theme",
        "title": "Hacker Matrix 1999",
        "description": "Nuansa hijau CRT fosfor retro dengan efek scanline ala mainframe.",
        "price": 600,
        "icon": "terminal",
        "sort_order": 3,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "nord-arctic",
        "kind": "theme",
        "title": "Nord Deep Arctic",
        "description": "Kombinasi biru laut dalam dan aksen frost yang menenangkan.",
        "price": 400,
        "icon": "ac_unit",
        "sort_order": 4,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "badge-debugger",
        "kind": "accessory",
        "title": 'Badge Gelar: "Guru Debugger"',
        "description": "Lencana kaca pembesar emas di samping namamu pada papan peringkat.",
        "price": 800,
        "icon": "search",
        "sort_order": 5,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "cyber-snake-hat",
        "kind": "accessory",
        "title": "Topi Cyber Snake Maskot",
        "description": "Topi visor berornamen ular Python digital untuk foto profilmu.",
        "price": 1000,
        "icon": "smart_toy",
        "sort_order": 6,
        "effect": None,
        "duration_minutes": None,
    },
    {
        "slug": "streak-freeze",
        "kind": "booster",
        "title": "Pelindung Streak (Freeze)",
        "description": "Melindungi streak dari reset saat terpaksa libur koding 1 hari.",
        "price": 200,
        "icon": "ac_unit",
        "sort_order": 7,
        "effect": "streak_freeze",
        "duration_minutes": None,
    },
    {
        "slug": "xp-potion",
        "kind": "booster",
        "title": "Ramuan 2x XP (15 Menit)",
        "description": "Mendapatkan 2x XP dari misi yang lulus selama 15 menit.",
        "price": 150,
        "icon": "science",
        "sort_order": 8,
        "effect": "xp_boost",
        "duration_minutes": 15,
    },
    {
        "slug": "refill-hearts",
        "kind": "booster",
        "title": "Isi Penuh Nyawa (5/5)",
        "description": "Mengembalikan semua nyawa seketika agar bebas mencoba lagi.",
        "price": 350,
        "icon": "favorite",
        "sort_order": 9,
        "effect": "hearts_refill",
        "duration_minutes": None,
    },
    {
        "slug": "infinite-hearts",
        "kind": "booster",
        "title": "Nyawa Tanpa Batas (1 Jam)",
        "description": "SyntaxError tidak akan mengurangi nyawa selama 60 menit.",
        "price": 450,
        "icon": "all_inclusive",
        "sort_order": 10,
        "effect": "hearts_unlimited",
        "duration_minutes": 60,
    },
)


def seed_store_items() -> dict:
    """Pastikan 10 item katalog ada; aman dijalankan berulang."""
    existing = {
        item.slug: item for item in db.session.scalars(db.select(StoreItem)).all()
    }
    created = updated = unchanged = 0
    for data in STORE_ITEMS:
        item = existing.get(data["slug"])
        if item is None:
            db.session.add(StoreItem(**data, is_active=True))
            created += 1
            continue
        changed = any(getattr(item, key) != value for key, value in data.items())
        if changed:
            for key, value in data.items():
                setattr(item, key, value)
            updated += 1
        else:
            unchanged += 1
    db.session.commit()
    return {"created": created, "updated": updated, "unchanged": unchanged}
