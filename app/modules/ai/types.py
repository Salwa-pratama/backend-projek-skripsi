"""Tipe data hasil pipeline AI."""

from dataclasses import dataclass, field


@dataclass
class Source:
    label: str
    section_title: str
    chapter_title: str
    url: str
    score: float
    text: str = ""

    def to_dict(self, include_text: bool = False) -> dict:
        data = {
            "label": self.label,
            "section_title": self.section_title,
            "chapter_title": self.chapter_title,
            "url": self.url,
            "score": round(float(self.score), 4),
        }
        if include_text:
            data["text"] = self.text
        return data


@dataclass
class AnswerResult:
    answer: str
    sources: list[Source] = field(default_factory=list)
    status: str = "ok"  # ok | degraded
    latency_ms: int = 0
    model: str = ""
    usage: dict = field(default_factory=dict)
    error: str | None = None

    def sources_dict(self) -> list[dict]:
        return [source.to_dict() for source in self.sources]
