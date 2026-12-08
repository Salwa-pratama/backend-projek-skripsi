"""Logika modul eksekusi kode mahasiswa."""

from ...common.errors import ValidationError
from ...common.security import current_user
from ..gamification.service import award_quest_completion
from ..store.service import consume_heart, guard_quest_run
from .quests import quest_for
from .runner import EvaluateError, evaluate

__all__ = ["run_code"]


def run_code(payload: dict) -> dict:
    code = payload.get("code")
    chapter_slug = payload.get("chapterSlug") or payload.get("chapter_slug")
    if not isinstance(code, str):
        raise ValidationError("Parameter 'code' harus berupa string.")
    if chapter_slug is not None and not isinstance(chapter_slug, str):
        raise ValidationError("Parameter 'chapterSlug' harus berupa string.")

    user = current_user()
    registered_quest = quest_for(chapter_slug) is not None
    if registered_quest:
        # Misi terdaftar tidak boleh dijalankan saat nyawa habis.
        guard_quest_run(user)

    try:
        result = evaluate(code, chapter_slug or None)
    except EvaluateError as exc:
        raise ValidationError(str(exc)) from exc

    # XP/koin hanya diberikan saat misi lulus; service menjaga idempotensi.
    if result.get("passed"):
        result.update(award_quest_completion(user, chapter_slug))
    elif registered_quest:
        # Percobaan misi terdaftar yang gagal menghabiskan 1 nyawa.
        consume_heart(user.id)

    return result

