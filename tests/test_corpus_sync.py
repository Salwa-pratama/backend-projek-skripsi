"""Test pipeline sinkron korpus dan endpoint admin resync."""

from app.extensions import db
from app.models.content import Chapter, Section
from app.modules.corpus_sync.seed import seed_from_documents
from app.modules.corpus_sync.service import diff_documents

CORPUS = [
    {
        "label": "dasar::variabel",
        "chapter_title": "Dasar",
        "section_title": "Variabel",
        "url": "/home/materi/dasar/variabel",
        "text": "Variabel adalah wadah nilai.",
    },
    {
        "label": "dasar::tipe",
        "chapter_title": "Dasar",
        "section_title": "Tipe",
        "url": "/home/materi/dasar/tipe",
        "text": "Tipe data menentukan isi.",
    },
]


def test_diff_detects_added_changed_removed():
    old = [
        {"label": "a::satu", "text": "versi lama"},
        {"label": "a::dua", "text": "tetap"},
        {"label": "a::tiga", "text": "akan hilang"},
    ]
    new = [
        {"label": "a::satu", "text": "versi baru"},
        {"label": "a::dua", "text": "tetap"},
        {"label": "a::empat", "text": "baru"},
    ]

    changes = diff_documents(old, new)

    assert changes["changed"] == ["a::satu"]
    assert changes["added"] == ["a::empat"]
    assert changes["removed"] == ["a::tiga"]
    assert changes["same"] == 1


def test_seed_from_documents_is_idempotent(app):
    with app.app_context():
        first = seed_from_documents(CORPUS)
        second = seed_from_documents(CORPUS)

        assert first["created_sections"] == 2
        assert second["created_sections"] == 0
        assert db.session.scalar(db.select(db.func.count()).select_from(Chapter)) == 1
        assert db.session.scalar(db.select(db.func.count()).select_from(Section)) == 2


def test_seed_updates_existing_body(app):
    with app.app_context():
        seed_from_documents(CORPUS)
        updated = [dict(item) for item in CORPUS]
        updated[0]["text"] = "Teks koreksi dari admin."
        result = seed_from_documents(updated)

        assert result["created_sections"] == 0
        assert result["updated_sections"] == 2
        section = db.session.scalars(
            db.select(Section).where(Section.label == "dasar::variabel")
        ).one()
        assert section.body == "Teks koreksi dari admin."


def test_resync_requires_token(client):
    response = client.post("/admin/corpus/resync")
    assert response.status_code == 401


def test_resync_forbidden_for_student(client, headers):
    response = client.post("/admin/corpus/resync", headers=headers)
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "forbidden"
