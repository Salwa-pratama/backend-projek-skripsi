"""Katalog badge fase 2B dan seed idempotennya.

Sumber data yang sama dipakai migrasi (salinan statis) dan command
`flask seed-badges`; jangan mengubah slug yang sudah terlanjur dipakai.
"""

from ...extensions import db
from ...models.gamification import Badge

BADGE_SEED = (
    {
        "slug": "first_quest",
        "title": "Langkah Pertama",
        "description": "Lulus misi pertamamu.",
        "icon": "flag",
        "tier": "bronze",
        "rule_kind": "quest_passed",
        "threshold": 1,
        "sort_order": 1,
    },
    {
        "slug": "streak_7",
        "title": "Konsisten Seminggu",
        "description": "Belajar 7 hari berturut-turut.",
        "icon": "local_fire_department",
        "tier": "silver",
        "rule_kind": "streak",
        "threshold": 7,
        "sort_order": 2,
    },
    {
        "slug": "level_5",
        "title": "Ahli Muda",
        "description": "Capai level 5.",
        "icon": "military_tech",
        "tier": "gold",
        "rule_kind": "level",
        "threshold": 5,
        "sort_order": 3,
    },
)


def seed_badges() -> dict:
    """Pastikan 3 badge katalog ada; aman dijalankan berulang."""
    existing = {
        badge.slug: badge
        for badge in db.session.scalars(db.select(Badge)).all()
    }
    created = 0
    updated = 0
    unchanged = 0
    for item in BADGE_SEED:
        badge = existing.get(item["slug"])
        if badge is None:
            db.session.add(Badge(**item))
            created += 1
            continue
        changed = any(getattr(badge, key) != value for key, value in item.items())
        if changed:
            for key, value in item.items():
                setattr(badge, key, value)
            updated += 1
        else:
            unchanged += 1
    db.session.commit()
    return {"created": created, "updated": updated, "unchanged": unchanged}
