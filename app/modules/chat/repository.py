"""Akses database modul chat."""

from sqlalchemy import func

from ...extensions import db
from ...models.chat import AiCallLog, ChatMessage, ChatSession, RetrievalEvent


def create_session(user_id: int, title: str | None = None) -> ChatSession:
    session = ChatSession(user_id=user_id, title=(title or "").strip() or "Sesi belajar")
    db.session.add(session)
    db.session.flush()
    return session


def get_session(session_id: int, user_id: int) -> ChatSession | None:
    return db.session.scalars(
        db.select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
    ).first()


def list_sessions(user_id: int, page: int, per_page: int) -> tuple[list[ChatSession], int]:
    base = db.select(ChatSession).where(ChatSession.user_id == user_id)
    total = db.session.scalar(
        db.select(func.count()).select_from(ChatSession).where(ChatSession.user_id == user_id)
    ) or 0
    rows = db.session.scalars(
        base.order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    return list(rows), total


def count_messages(session_id: int) -> int:
    return db.session.scalar(
        db.select(func.count()).select_from(ChatMessage).where(ChatMessage.session_id == session_id)
    ) or 0


def message_counts_for_sessions(session_ids: list[int]) -> dict[int, int]:
    if not session_ids:
        return {}
    rows = db.session.execute(
        db.select(ChatMessage.session_id, func.count(ChatMessage.id))
        .where(ChatMessage.session_id.in_(session_ids))
        .group_by(ChatMessage.session_id)
    ).all()
    return {session_id: total for session_id, total in rows}


def add_message(
    session_id: int,
    *,
    role: str,
    content: str,
    sources: list | None = None,
) -> ChatMessage:
    message = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        sources=sources or [],
    )
    db.session.add(message)
    db.session.flush()
    return message


def list_messages(session_id: int, page: int, per_page: int) -> tuple[list[ChatMessage], int]:
    total = db.session.scalar(
        db.select(func.count()).select_from(ChatMessage).where(ChatMessage.session_id == session_id)
    ) or 0
    rows = db.session.scalars(
        db.select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    return list(rows), total


def log_retrieval(message_id: int, query: str, sources: list) -> None:
    for rank, source in enumerate(sources, start=1):
        db.session.add(
            RetrievalEvent(
                message_id=message_id,
                query=query,
                section_label=source.label,
                score=float(source.score),
                rank=rank,
            )
        )


def log_ai_call(message_id: int, result) -> None:
    usage = result.usage or {}
    db.session.add(
        AiCallLog(
            message_id=message_id,
            provider="instabox",
            model=result.model or "unknown",
            status=result.status,
            latency_ms=result.latency_ms,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            error=(result.error or None),
        )
    )
