"""Sumber kebenaran backend untuk penilaian quest.

Sumber utama: tabel `quests` di database (bisa diisi lewat `flask seed-quests`).
Dict di bawah adalah fallback (mis. saat konteks aplikasi tidak tersedia, mis.
unit test tanpa database) sekaligus data untuk seed.

Untuk menambah/mengubah misi: edit QUESTS di bawah, lalu jalankan
`flask seed-quests` agar tabel `quests` ikut sinkron.
"""

# slug -> required_nodes + expected_output_snippet
QUESTS: dict[str, dict] = {
    "variabel-dan-tipe-data": {
        "title": "Misi 1: Variabel, Operasi Aritmetika & Tipe Data",
        "required_nodes": ["Assign", "BinOp", "Call"],
        "expected_output_snippet": "48.0",
    },
    "percabangan": {
        "title": "Misi 2: Percabangan If-Else",
        "required_nodes": ["If", "Compare", "Call"],
        "expected_output_snippet": "Nilai: B",
    },
    "perulangan": {
        "title": "Misi 3: Akumulasi Data dengan Loop for & range",
        "required_nodes": ["For", "Call"],
        "expected_output_snippet": "15",
    },
    "fungsi": {
        "title": "Misi 4: Fungsi",
        "required_nodes": ["FunctionDef", "Return", "Call"],
        "expected_output_snippet": "80000",
    },
    "list-dan-dictionary": {
        "title": "Misi 5: List & Dictionary",
        "required_nodes": ["Dict", "List", "Call"],
        "expected_output_snippet": "95",
    },
    "percabangan-warung-pintar": {
        "title": "Kasir Warung Bu Sri (studi kasus)",
        "required_nodes": ["Assign", "If", "Compare", "Call"],
        "expected_output_snippet": "Kembalian",
    },
}


def quest_for(slug: str | None) -> dict | None:
    if not slug:
        return None

    try:
        from flask import has_app_context

        if has_app_context():
            from ...models.quest import Quest

            row = Quest.query.filter_by(slug=slug, is_active=True).first()
            if row is not None:
                return {
                    "required_nodes": list(row.required_nodes or []),
                    "expected_output_snippet": row.expected_output_snippet or "",
                }
    except Exception:  # noqa: BLE001 - fallback ke data statis bila DB belum siap
        pass

    quest = QUESTS.get(slug)
    if quest is None:
        return None
    return {
        "required_nodes": list(quest["required_nodes"]),
        "expected_output_snippet": quest["expected_output_snippet"],
    }


def seed_quests() -> dict:
    """Upsert semua quest dari QUESTS ke tabel `quests`. Idempoten."""
    from ...extensions import db
    from ...models.quest import Quest

    created = updated = unchanged = 0
    for index, (slug, data) in enumerate(QUESTS.items()):
        row = Quest.query.filter_by(slug=slug).first()
        payload = {
            "title": data["title"],
            "required_nodes": list(data["required_nodes"]),
            "expected_output_snippet": data["expected_output_snippet"],
            "order_index": index,
            "is_active": True,
        }
        if row is None:
            db.session.add(Quest(slug=slug, **payload))
            created += 1
        elif (
            row.title != payload["title"]
            or list(row.required_nodes or []) != payload["required_nodes"]
            or (row.expected_output_snippet or "") != payload["expected_output_snippet"]
            or (row.order_index or 0) != payload["order_index"]
            or not row.is_active
        ):
            for key, value in payload.items():
                setattr(row, key, value)
            updated += 1
        else:
            unchanged += 1

    db.session.commit()
    return {"created": created, "updated": updated, "unchanged": unchanged}
