"""Business logic modul feedback."""

from ...common.errors import NotFoundError, ValidationError
from ...extensions import db
from ...models.feedback import Feedback
from . import repository


def submit(*, user_id: int, message_id: int, rating: int, comment: str | None) -> Feedback:
    message = repository.get_owned_message(message_id, user_id)
    if message is None:
        raise NotFoundError("Pesan tidak ditemukan.")
    if message.role != "assistant":
        raise ValidationError("Feedback hanya untuk jawaban asisten.")

    feedback = repository.get_by_message(message_id)
    if feedback is None:
        feedback = repository.create(
            message_id=message_id,
            user_id=user_id,
            rating=rating,
            comment=comment,
        )
    else:
        feedback.rating = rating
        feedback.comment = comment

    db.session.commit()
    return feedback
