"""Router modul feedback."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from .controller import create_feedback
from .schema import FeedbackCreateSchema, FeedbackEnvelope

blp = Blueprint("feedback", __name__, url_prefix="/feedback", description="Feedback jawaban AI")


@blp.route("", methods=["POST"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@blp.arguments(FeedbackCreateSchema)
@blp.response(201, FeedbackEnvelope)
def create_feedback_view(payload):
    return create_feedback(payload)
