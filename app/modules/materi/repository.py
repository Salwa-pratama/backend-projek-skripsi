"""Akses database modul materi."""

from sqlalchemy import func

from ...extensions import db
from ...models.content import Chapter, Section


def list_chapters() -> list[Chapter]:
    return list(
        db.session.scalars(
            db.select(Chapter).order_by(Chapter.order_index, Chapter.id)
        ).all()
    )


def get_chapter_by_slug(slug: str) -> Chapter | None:
    return db.session.scalars(
        db.select(Chapter).where(Chapter.slug == slug)
    ).first()


def get_chapter_sections(chapter_id: int) -> list[Section]:
    return list(
        db.session.scalars(
            db.select(Section)
            .where(Section.chapter_id == chapter_id)
            .order_by(Section.order_index, Section.id)
        ).all()
    )


def count_sections_by_chapter() -> dict[int, int]:
    rows = db.session.execute(
        db.select(Section.chapter_id, func.count(Section.id)).group_by(Section.chapter_id)
    ).all()
    return {chapter_id: total for chapter_id, total in rows}


def get_section_by_label(label: str) -> Section | None:
    return db.session.scalars(
        db.select(Section).where(Section.label == label)
    ).first()
