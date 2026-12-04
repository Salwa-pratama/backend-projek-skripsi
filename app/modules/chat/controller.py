"""Controller modul chat."""

from ...common.responses import ok
from ...common.security import current_user
from . import service


def _serialize_session(session, message_count: int) -> dict:
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
        "message_count": message_count,
    }


def _serialize_message(message) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "sources": message.sources or [],
        "created_at": message.created_at.isoformat() if message.created_at else None,
    }


def create_session(payload: dict):
    user = current_user()
    session = service.create_session(user.id, payload.get("title"))
    return ok(_serialize_session(session, 0))


def list_sessions():
    from ...common.pagination import parse_pagination

    user = current_user()
    page, per_page = parse_pagination()
    sessions, counts, meta = service.list_sessions(user.id, page, per_page)
    return ok([_serialize_session(s, counts.get(s.id, 0)) for s in sessions], meta)


def get_session(session_id: int):
    from ..chat import repository

    user = current_user()
    session = service.get_session(user.id, session_id)
    return ok(_serialize_session(session, repository.count_messages(session.id)))


def list_messages(session_id: int):
    from ...common.pagination import parse_pagination

    user = current_user()
    page, per_page = parse_pagination(default_per_page=50)
    messages, meta = service.list_messages(user.id, session_id, page, per_page)
    return ok([_serialize_message(message) for message in messages], meta)


def send_message(session_id: int, payload: dict):
    user = current_user()
    return ok(service.send_message(user.id, session_id, payload["message"]))
