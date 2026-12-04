"""Controller modul feedback."""

from ...common.responses import ok
from ...common.security import current_user
from .service import submit


def create_feedback(payload: dict):
    user = current_user()
    feedback = submit(
        user_id=user.id,
        message_id=payload["message_id"],
        rating=payload["rating"],
        comment=payload.get("comment"),
    )
    return ok(
        {
            "id": feedback.id,
            "message_id": feedback.message_id,
            "rating": feedback.rating,
            "comment": feedback.comment,
            "created_at": feedback.created_at.isoformat() if feedback.created_at else None,
        }
    )
