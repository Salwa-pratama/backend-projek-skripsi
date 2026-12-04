"""Loader metadata korpus SBERT."""

import json
from pathlib import Path

REQUIRED_KEYS = ("label", "section_title", "chapter_title", "url", "text")


def load_corpus(path: str | Path) -> list[dict]:
    """Muat corpus_metadata_v2.json dan pastikan field wajib ada."""
    corpus_path = Path(path)
    if not corpus_path.exists():
        return []

    with corpus_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    corpus = []
    for index, item in enumerate(raw):
        missing = [key for key in REQUIRED_KEYS if key not in item]
        if missing:
            raise ValueError(f"corpus item #{index} tidak punya field: {missing}")
        corpus.append(
            {
                "label": item["label"],
                "section_title": item["section_title"],
                "chapter_title": item["chapter_title"],
                "url": item["url"],
                "text": item["text"],
            }
        )
    return corpus
