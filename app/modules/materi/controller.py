"""Controller modul materi."""

from ...common.responses import ok
from . import service


def _serialize_section(section, include_body: bool = False) -> dict:
    data = {
        "id": section.id,
        "label": section.label,
        "section_slug": section.section_slug,
        "chapter_slug": section.chapter_slug,
        "chapter_title": section.chapter_title,
        "title": section.title,
        "url": section.url,
        "order_index": section.order_index,
    }
    if include_body:
        data["body"] = section.body
    return data


def _serialize_chapter(chapter, section_count: int, sections=None) -> dict:
    data = {
        "id": chapter.id,
        "slug": chapter.slug,
        "title": chapter.title,
        "description": chapter.description,
        "order_index": chapter.order_index,
        "section_count": section_count,
    }
    if sections is not None:
        data["sections"] = [_serialize_section(section) for section in sections]
    return data


def list_chapters():
    chapters, counts = service.list_chapters()
    data = [
        _serialize_chapter(chapter, counts.get(chapter.id, 0))
        for chapter in chapters
    ]
    return ok(data, {"total": len(data)})


def get_chapter(slug: str):
    chapter, sections = service.get_chapter(slug)
    return ok(_serialize_chapter(chapter, len(sections), sections))


def get_section(label: str):
    section = service.get_section(label)
    return ok(_serialize_section(section, include_body=True))
