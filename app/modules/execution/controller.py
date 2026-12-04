"""Logika modul eksekusi kode mahasiswa."""

from ...common.errors import ValidationError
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
        return evaluate(code, chapter_slug or None)
    except EvaluateError as exc:
        raise ValidationError(str(exc)) from exc
