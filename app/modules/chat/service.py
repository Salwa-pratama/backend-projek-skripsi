"""Business logic modul chat: orkestrasi retrieval, LLM, dan penyimpanan."""

import logging

from flask import current_app

from ...common.errors import NotFoundError
from ...common.pagination import pagination_meta
from ...extensions import db
from ...models.chat import ChatMessage, ChatSession
from ..ai.types import AnswerResult
from . import repository

logger = logging.getLogger(__name__)


def create_session(user_id: int, title: str | None = None) -> ChatSession:
    session = repository.create_session(user_id, title)
    db.session.commit()
    return session


def get_session(user_id: int, session_id: int) -> ChatSession:
    session = repository.get_session(session_id, user_id)
    if session is None:
        raise NotFoundError("Sesi chat tidak ditemukan.")
    return session


def list_sessions(user_id: int, page: int, per_page: int):
    sessions, total = repository.list_sessions(user_id, page, per_page)
    counts = repository.message_counts_for_sessions([session.id for session in sessions])
    return sessions, counts, pagination_meta(page, per_page, total)


def list_messages(user_id: int, session_id: int, page: int, per_page: int):
    get_session(user_id, session_id)
    messages, total = repository.list_messages(session_id, page, per_page)
    return messages, pagination_meta(page, per_page, total)


def _fallback_result(error: str) -> AnswerResult:
    return AnswerResult(
        answer=(
            "Maaf, layanan penjelas sedang tidak bisa dihubungi. "
            "Coba kirim ulang pertanyaanmu sebentar lagi ya. "
            "Mau lanjut ke topik lain dulu?"
        ),
        sources=[],
        status="error",
        latency_ms=0,
        model="unavailable",
        error=error[:500],
    )


def send_message(user_id: int, session_id: int, text: str) -> dict:
    session = get_session(user_id, session_id)  # sekaligus cek kepemilikan
    text = text.strip()
    if not text:
        from ...common.errors import ValidationError

        raise ValidationError("Pesan tidak boleh kosong.")

    if session.title == "Sesi belajar" and repository.count_messages(session.id) == 0:
        session.title = text[:80]

    repository.add_message(session.id, role="user", content=text)
    # Commit dulu supaya transaksi tidak terbuka selama panggilan LLM.
    db.session.commit()

    pipeline = current_app.extensions["ai"]
    try:
        result = pipeline.answer(text)
    except Exception as exc:  # noqa: BLE001 - API tidak boleh 500 karena AI
        logger.exception("pipeline AI gagal")
        result = _fallback_result(str(exc))

    assistant = repository.add_message(
        session.id,
        role="assistant",
        content=result.answer,
        sources=result.sources_dict(),
    )
    repository.log_retrieval(assistant.id, text, result.sources)
    repository.log_ai_call(assistant.id, result)
    db.session.commit()

    return {
        "session_id": session.id,
        "message_id": assistant.id,
        "answer": result.answer,
        "sources": result.sources_dict(),
        "status": result.status,
        "latency_ms": result.latency_ms,
        "model": result.model,
    }
