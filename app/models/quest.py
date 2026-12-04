"""Misi (quest) kurikulum: kriteria penilaian untuk eksekusi kode.

Sumber kebenaran backend untuk grading. Awalnya diduplikasi dari
frontend/lib/quests.ts; sekarang disimpan di tabel `quests` dan bisa
disinkronkan lewat `flask seed-quests`.
"""

from ..extensions import db
from .base import TimestampMixin


class Quest(TimestampMixin, db.Model):
    __tablename__ = "quests"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    title = db.Column(db.String(200), nullable=False, default="")
    required_nodes = db.Column(db.JSON, nullable=False, default=list)
    expected_output_snippet = db.Column(db.String(200), nullable=True)
    order_index = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
