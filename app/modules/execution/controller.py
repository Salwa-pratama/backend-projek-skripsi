"""Logika modul eksekusi kode mahasiswa."""

from ...common.errors import ValidationError
from ...common.security import current_user
from ..gamification.service import award_quest_completion
from .runner import EvaluateError, evaluate

__all__ = ["run_code"]


def run_code(payload: dict) -> dict:
    code = payload.get("code")
    chapter_slug = payload.get("chapterSlug") or payload.get("chapter_slug")
    if not isinstance(code, str):
        raise ValidationError("Parameter 'code' harus berupa string.")
    if chapter_slug is not None and not isinstance(chapter_slug, str):
        raise ValidationError("Parameter 'chapterSlug' harus berupa string.")

    try:
        result = evaluate(code, chapter_slug or None)
    except EvaluateError as exc:
        raise ValidationError(str(exc)) from exc

    # XP/koin hanya diberikan saat misi lulus; service menjaga idempotensi.
    if result.get("passed"):
        result.update(award_quest_completion(current_user(), chapter_slug))

    return result

