"""Business logic modul materi (baca saja)."""

from ...common.errors import NotFoundError
from ...models.content import Chapter, Section
from . import repository


def list_chapters() -> tuple[list[Chapter], dict[int, int]]:
    chapters = repository.list_chapters()
    counts = repository.count_sections_by_chapter()
    return chapters, counts


def get_chapter(slug: str) -> tuple[Chapter, list[Section]]:
    chapter = repository.get_chapter_by_slug(slug)
    if chapter is None:
        raise NotFoundError("Bab tidak ditemukan.")
    return chapter, repository.get_chapter_sections(chapter.id)


def get_section(label: str) -> Section:
    section = repository.get_section_by_label(label)
    if section is None:
        raise NotFoundError("Section tidak ditemukan.")
    return section
