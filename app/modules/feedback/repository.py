"""Akses database modul feedback."""

from ...extensions import db
from ...models.chat import ChatMessage, ChatSession
from ...models.feedback import Feedback


def get_owned_message(message_id: int, user_id: int) -> ChatMessage | None:
    return db.session.scalars(
        db.select(ChatMessage)
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .where(ChatMessage.id == message_id, ChatSession.user_id == user_id)
    ).first()


def get_by_message(message_id: int) -> Feedback | None:
    return db.session.scalars(
        db.select(Feedback).where(Feedback.message_id == message_id)
    ).first()


def create(*, message_id: int, user_id: int, rating: int, comment: str | None) -> Feedback:
    feedback = Feedback(
        message_id=message_id,
        user_id=user_id,
        rating=rating,
        comment=comment,
    )
    db.session.add(feedback)
    return feedback
