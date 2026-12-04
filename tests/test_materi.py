from app.extensions import db
from app.models.content import Chapter, Section


def _seed_chapter():
    chapter = Chapter(slug="percabangan", title="Percabangan", order_index=1)
    db.session.add(chapter)
    db.session.flush()
    db.session.add(
        Section(
            label="percabangan::if-statements",
            section_slug="if-statements",
            chapter_slug="percabangan",
            chapter_title="Percabangan",
            title="Statements if",
            url="/home/materi/percabangan/if-statements",
            body="If menjalankan blok saat kondisi benar.",
            order_index=0,
            chapter_id=chapter.id,
        )
    )
    db.session.commit()


def test_list_and_detail_chapter(client, app):
    with app.app_context():
        _seed_chapter()

    listing = client.get("/materi/chapters")
    assert listing.status_code == 200
    data = listing.get_json()["data"]
    assert len(data) == 1
    assert data[0]["section_count"] == 1

    detail = client.get("/materi/chapters/percabangan")
    assert detail.status_code == 200
    assert detail.get_json()["data"]["sections"][0]["title"] == "Statements if"


def test_section_detail_by_label(client, app):
    with app.app_context():
        _seed_chapter()

    response = client.get("/materi/sections/percabangan::if-statements")
    assert response.status_code == 200
    assert response.get_json()["data"]["url"] == "/home/materi/percabangan/if-statements"


def test_unknown_chapter_returns_404(client):
    response = client.get("/materi/chapters/tidak-ada")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"
