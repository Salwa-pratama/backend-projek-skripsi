"""Loader korpus baru (projek3/frontend/content/corpus) dan pembangun section card.

Section card adalah representasi satu section yang dipakai untuk dua hal:
1. Konteks prompt saat generate query sintetis.
2. Dokumen positif saat fine-tuning / evaluasi retrieval.

Label dataset memakai format komposit ``chapter_slug::section_id`` karena
``section_id`` tidak unik lintas bab (contoh: ``comparisons`` ada di bab
``percabangan`` dan ``variabel-dan-tipe-data``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_CORPUS_DIR = Path(
    "/media/pratama/Data/Other/SELURUH FILE PERKULIAHAN/SKRIPSI/"
    "projek3/frontend/content/corpus"
)

CATEGORIES = ["formal", "santai", "error-based", "confusion", "perbandingan"]


def load_env(path: str | Path) -> dict[str, str]:
    """Baca file .env sederhana tanpa dependency python-dotenv."""
    env: dict[str, str] = {}
    path = Path(path)
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def mask_secret(value: str) -> str:
    value = (value or "").strip()
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * max(4, len(value) - 8) + value[-4:]


def _block_text(block: dict[str, Any]) -> str:
    if block.get("type") == "code":
        return block.get("code", "") or ""
    return block.get("md", "") or block.get("text", "") or ""


def load_corpus(corpus_dir: str | Path = DEFAULT_CORPUS_DIR) -> tuple[dict, dict[str, dict]]:
    """Return (index.json, {chapter_slug: chapter_json})."""
    corpus_dir = Path(corpus_dir)
    index = json.loads((corpus_dir / "index.json").read_text(encoding="utf-8"))
    chapters: dict[str, dict] = {}
    for chapter_meta in index["chapters"]:
        slug = chapter_meta["slug"]
        chapters[slug] = json.loads(
            (corpus_dir / f"{slug}.json").read_text(encoding="utf-8")
        )
    return index, chapters


def _format_card(card: dict[str, Any], max_prose_chars: int = 3000) -> str:
    prose = card["prose"][:max_prose_chars].strip()
    # Urutan sengaja menaruh informasi paling diskriminatif di awal, karena
    # model MiniLM memotong input pada max_seq_length (256 token).
    lines = [
        f"Section: {card['section_title']}",
        f"Bab {card['chapter_order']}: {card['chapter_title']}",
        "Poin kunci: " + "; ".join(card["chapter_key_points"]),
        "Tujuan bab: " + "; ".join(card["chapter_objectives"]),
        f"Ringkasan bab: {card['chapter_description']}",
        f"Materi: {prose}",
    ]
    if card["code_summary"].strip():
        lines.append("Contoh kode (konteks, jangan disalin ke pertanyaan):")
        lines.append(card["code_summary"].strip())
    return "\n".join(lines).strip()


def build_section_cards(
    corpus_dir: str | Path = DEFAULT_CORPUS_DIR,
) -> list[dict[str, Any]]:
    """Bangun 31 section card, terurut sesuai urutan bab di index."""
    index, chapters = load_corpus(corpus_dir)
    cards: list[dict[str, Any]] = []

    for chapter_meta in sorted(index["chapters"], key=lambda c: c.get("order", 0)):
        slug = chapter_meta["slug"]
        chapter = chapters[slug]
        for section in chapter.get("sections", []):
            prose_parts: list[str] = []
            code_parts: list[str] = []
            for block in section.get("blocks", []):
                if block.get("type") == "code":
                    code_parts.append(block.get("code", "") or "")
                else:
                    text = _block_text(block)
                    if text.strip():
                        prose_parts.append(text.strip())

            prose = "\n\n".join(prose_parts)
            code_summary = "\n\n".join(part[:500] for part in code_parts[:2])
            section_id = section["id"]
            label = f"{slug}::{section_id}"

            card: dict[str, Any] = {
                "chapter_slug": slug,
                "chapter_order": chapter.get("order", chapter_meta.get("order", 0)),
                "chapter_title": chapter.get("title", chapter_meta.get("title", "")),
                "chapter_subtitle": chapter.get("subtitle", ""),
                "chapter_description": chapter.get("description", ""),
                "chapter_objectives": chapter.get("objectives", []),
                "chapter_key_points": chapter.get("keyPoints", []),
                "section_id": section_id,
                "section_title": section.get("title", section_id),
                "section_url": f"/home/materi/{slug}/{section_id}",
                "doc_url": (section.get("source") or {}).get("url", ""),
                "doc_title": (section.get("source") or {}).get("docTitle", ""),
                "prose": prose,
                "code_summary": code_summary,
                "block_count": section.get("blockCount", len(section.get("blocks", []))),
                "word_count": section.get("wordCount", len(prose.split())),
                "label": label,
            }
            card["card_text"] = _format_card(card)
            cards.append(card)

    return cards


def card_by_label(cards: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {card["label"]: card for card in cards}


def section_label(chapter_slug: str, section_id: str) -> str:
    return f"{chapter_slug}::{section_id}"


def normalize_text(text: str) -> str:
    """Normalisasi untuk deduplikasi query."""
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


# Pasangan section yang isinya mirip / rawan tertukar. Dipakai untuk:
# - laporan confusion matrix
# - hard negative saat fine-tuning
CONFUSABLE_PAIRS: dict[str, list[str]] = {
    "percabangan::if-statements": ["percabangan::the-if-statement"],
    "percabangan::the-if-statement": ["percabangan::if-statements"],
    "perulangan::for-statements": ["perulangan::the-for-statement"],
    "perulangan::the-for-statement": ["perulangan::for-statements"],
    "list-dan-dictionary::lists": ["list-dan-dictionary::more-on-lists"],
    "list-dan-dictionary::more-on-lists": ["list-dan-dictionary::lists"],
    "percabangan::comparisons": ["variabel-dan-tipe-data::comparisons"],
    "variabel-dan-tipe-data::comparisons": ["percabangan::comparisons"],
    "percabangan::boolean-operations": [
        "variabel-dan-tipe-data::boolean-operations-and-or-not"
    ],
    "variabel-dan-tipe-data::boolean-operations-and-or-not": [
        "percabangan::boolean-operations"
    ],
}
