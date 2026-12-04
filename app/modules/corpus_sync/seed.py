"""Seed tabel chapters/sections dari daftar dokumen korpus (idempotent)."""

from __future__ import annotations

from ...extensions import db
from ...models.content import Chapter, Section


def seed_from_documents(corpus: list[dict]) -> dict:
    """Sinkronkan chapters/sections tanpa menghapus data lain.

    Hanya menambah bab/section baru dan memperbarui yang sudah ada. Section
    yang hilang dari korpus tidak dihapus otomatis agar aman.
    """
    chapters = {chapter.slug: chapter for chapter in db.session.scalars(db.select(Chapter)).all()}
    sections = {section.label: section for section in db.session.scalars(db.select(Section)).all()}
    chapter_order: dict[str, int] = {}
    section_order: dict[str, int] = {}

    created_chapters = 0
    created_sections = 0
    updated_sections = 0

    for item in corpus:
        label = item["label"]
        if "::" not in label:
            continue
        chapter_slug = label.split("::", 1)[0]

        chapter = chapters.get(chapter_slug)
        if chapter is None:
            chapter_order[chapter_slug] = len(chapter_order)
            chapter = Chapter(
                slug=chapter_slug,
                title=item["chapter_title"],
                order_index=chapter_order[chapter_slug],
            )
            db.session.add(chapter)
            db.session.flush()
            chapters[chapter_slug] = chapter
            created_chapters += 1

        order = section_order.get(chapter_slug, 0)
        section_order[chapter_slug] = order + 1

        section = sections.get(label)
        if section is None:
            section = Section(
                label=label,
                section_slug=label.split("::", 1)[1],
                chapter_slug=chapter_slug,
                chapter_title=item["chapter_title"],
                title=item["section_title"],
                url=item["url"],
                body=item["text"],
                order_index=order,
                chapter_id=chapter.id,
            )
            db.session.add(section)
            sections[label] = section
            created_sections += 1
        else:
            section.title = item["section_title"]
            section.url = item["url"]
            section.body = item["text"]
            section.chapter_title = item["chapter_title"]
            section.order_index = order
            section.chapter_id = chapter.id
            updated_sections += 1

    db.session.commit()
    return {
        "chapters": len(chapters),
        "sections": len(sections),
        "created_chapters": created_chapters,
        "created_sections": created_sections,
        "updated_sections": updated_sections,
    }
