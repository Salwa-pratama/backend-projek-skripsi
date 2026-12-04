"""Fallback retrieval leksikal saat SBERT belum tersedia.

Cukup untuk dev/test dan menjaga API tetap hidup saat model gagal dimuat.
"""

import math
import re

from .types import Source

_STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "ini", "itu", "aku",
    "saya", "kamu", "gimana", "bagaimana", "cara", "apa", "kenapa", "mengapa",
    "adalah", "pada", "atau", "juga", "bisa", "tidak", "nggak", "gak", "nya",
    "kerja", "materi", "belajar", "bingung", "paham", "maksud",
    "the", "a", "an", "is", "are", "how", "what", "why", "to", "of", "in",
}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    # Panjang >= 2 supaya kata kunci penting seperti "if" / "for" tidak hilang.
    return {word for word in words if len(word) >= 2 and word not in _STOPWORDS}


class LexicalRouter:
    def __init__(self, corpus: list[dict]):
        self.corpus = corpus

    @property
    def available(self) -> bool:
        return bool(self.corpus)

    def search(self, query: str, top_k: int = 3) -> list[Source]:
        query_tokens = _tokens(query)
        if not query_tokens:
            return []

        scored = []
        for item in self.corpus:
            doc_tokens = _tokens(f"{item['section_title']} {item['chapter_title']} {item['text']}")
            if not doc_tokens:
                continue
            overlap = len(query_tokens & doc_tokens)
            if not overlap:
                continue
            # cosine kasar + boost judul section
            score = overlap / math.sqrt(len(doc_tokens) * len(query_tokens))
            title_overlap = len(query_tokens & _tokens(item["section_title"]))
            score += 0.05 * title_overlap
            scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            Source(
                label=item["label"],
                section_title=item["section_title"],
                chapter_title=item["chapter_title"],
                url=item["url"],
                text=item["text"],
                score=min(score, 0.99),
            )
            for score, item in scored[:top_k]
        ]
