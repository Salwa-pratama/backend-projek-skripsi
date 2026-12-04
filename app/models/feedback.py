"""Feedback pengguna terhadap jawaban asisten (bahan evaluasi skripsi)."""

from ..extensions import db
from .base import utcnow


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_messages.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rating = db.Column(db.Integer, nullable=False)  # 1..5
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="feedbacks")
    message = db.relationship("ChatMessage")

    __table_args__ = (db.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating"),)
