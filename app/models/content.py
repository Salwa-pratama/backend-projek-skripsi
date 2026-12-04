"""Kurikulum: bab dan section materi."""

from ..extensions import db
from .base import TimestampMixin


class Chapter(TimestampMixin, db.Model):
    __tablename__ = "chapters"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    order_index = db.Column(db.Integer, nullable=False, default=0)

    sections = db.relationship(
        "Section",
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Section.order_index",
    )


class Section(TimestampMixin, db.Model):
    __tablename__ = "sections"

    id = db.Column(db.Integer, primary_key=True)
    # label komposit: "<chapter_slug>::<section_id>"
    label = db.Column(db.String(200), nullable=False, unique=True, index=True)
    section_slug = db.Column(db.String(120), nullable=False)
    chapter_slug = db.Column(db.String(120), nullable=False, index=True)
    chapter_title = db.Column(db.String(200), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    body = db.Column(db.Text, nullable=True)
    order_index = db.Column(db.Integer, nullable=False, default=0)

    chapter_id = db.Column(
        db.Integer,
        db.ForeignKey("chapters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chapter = db.relationship("Chapter", back_populates="sections")
