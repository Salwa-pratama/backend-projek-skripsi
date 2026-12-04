"""Router modul chat."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from ...extensions import limiter
from .controller import (
    create_session,
    get_session,
    list_messages,
    list_sessions,
    send_message,
)
from .schema import (
    MessageCreateSchema,
    MessageListEnvelope,
    ReplyEnvelope,
    SessionCreateSchema,
    SessionEnvelope,
    SessionListEnvelope,
)

blp = Blueprint("chat", __name__, url_prefix="/chat", description="Sesi belajar & jawaban AI")


@blp.route("/sessions", methods=["POST"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@blp.arguments(SessionCreateSchema)
@blp.response(201, SessionEnvelope)
def create_session_view(payload):
    return create_session(payload)


@blp.route("/sessions", methods=["GET"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@blp.response(200, SessionListEnvelope)
def list_sessions_view():
    return list_sessions()


@blp.route("/sessions/<int:session_id>", methods=["GET"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@blp.response(200, SessionEnvelope)
def get_session_view(session_id):
    return get_session(session_id)


@blp.route("/sessions/<int:session_id>/messages", methods=["GET"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@blp.response(200, MessageListEnvelope)
def list_messages_view(session_id):
    return list_messages(session_id)


@blp.route("/sessions/<int:session_id>/messages", methods=["POST"])
@jwt_required()
@blp.doc(security=[{"jwt": []}])
@limiter.limit("20 per minute")
@blp.arguments(MessageCreateSchema)
@blp.response(200, ReplyEnvelope)
def send_message_view(payload, session_id):
    return send_message(session_id, payload)
