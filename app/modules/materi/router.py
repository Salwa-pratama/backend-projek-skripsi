"""Router modul materi (publik)."""

from flask_smorest import Blueprint

from .controller import get_chapter, get_section, list_chapters
from .schema import ChapterDetailEnvelope, ChapterListEnvelope, SectionEnvelope

blp = Blueprint("materi", __name__, url_prefix="/materi", description="Kurikulum & materi")


@blp.route("/chapters")
@blp.response(200, ChapterListEnvelope)
def chapters_view():
    return list_chapters()


@blp.route("/chapters/<string:slug>")
@blp.response(200, ChapterDetailEnvelope)
def chapter_detail_view(slug):
    return get_chapter(slug)


@blp.route("/sections/<path:label>")
@blp.response(200, SectionEnvelope)
def section_detail_view(label):
    return get_section(label)
