"""Pipeline AI: retrieval SBERT -> prompt -> Qwen, dengan fallback yang jelas."""

import logging
import time

from .corpus import load_corpus
from .lexical_router import LexicalRouter
from .llm_client import LLMClient
from .prompt_builder import SYSTEM_PROMPT, build_user_prompt
from .sbert_router import SbertRouter
from .types import AnswerResult, Source

logger = logging.getLogger(__name__)


class AIPipeline:
    def __init__(
        self,
        *,
        artifacts_dir: str,
        corpus_path: str,
        enabled: bool = True,
        top_k: int = 3,
        min_score: float = 0.15,
        max_context_chars: int = 1800,
        llm_base_url: str = "",
        llm_api_key: str = "",
        llm_model: str = "qwen3-4b",
        llm_timeout: int = 30,
        llm_max_retries: int = 1,
        llm_mock: bool = False,
    ):
        self.enabled = enabled
        self.top_k = top_k
        self.min_score = min_score
        self.max_context_chars = max_context_chars
        self.corpus_path = corpus_path
        self.artifacts_dir = artifacts_dir

        corpus = load_corpus(corpus_path) if enabled else []
        self.sbert = SbertRouter(artifacts_dir) if enabled else None
        self.lexical = LexicalRouter(corpus)
        self.llm = LLMClient(
            base_url=llm_base_url,
            api_key=llm_api_key,
            model=llm_model,
            timeout_seconds=llm_timeout,
            max_retries=llm_max_retries,
            mock=llm_mock,
        )
        self.model = llm_model

    @classmethod
    def from_config(cls, config) -> "AIPipeline":
        return cls(
            artifacts_dir=config["AI_ARTIFACTS_DIR"],
            corpus_path=config["CORPUS_METADATA_PATH"],
            enabled=config.get("AI_ENABLED", True),
            top_k=config.get("AI_TOP_K", 3),
            min_score=config.get("AI_MIN_SCORE", 0.15),
            max_context_chars=config.get("AI_MAX_CONTEXT_CHARS", 1800),
            llm_base_url=config.get("LLM_BASE_URL", ""),
            llm_api_key=config.get("LLM_API_KEY", ""),
            llm_model=config.get("LLM_MODEL", "qwen3-4b"),
            llm_timeout=config.get("LLM_TIMEOUT_SECONDS", 30),
            llm_max_retries=config.get("LLM_MAX_RETRIES", 1),
            llm_mock=config.get("LLM_MOCK", False),
        )

    def warmup(self) -> bool:
        if not self.sbert:
            return False
        return self.sbert.load()

    def reload(self) -> dict:
        """Muat ulang korpus + model setelah artefak retrieval diperbarui."""
        self.lexical = LexicalRouter(load_corpus(self.corpus_path))
        if self.sbert is not None:
            self.sbert.reload()
        return self.status()

    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "sbert_loaded": bool(self.sbert and self.sbert.available),
            "lexical_fallback": self.lexical.available,
            "llm_mock": self.llm.mock,
            "llm_model": self.model,
        }

    def retrieve(self, query: str) -> list[Source]:
        sources: list[Source] = []
        if self.sbert:
            sources = self.sbert.search(query, top_k=self.top_k)

        if not sources:
            sources = self.lexical.search(query, top_k=self.top_k)

        # Jangan buang hasil skor rendah saat fallback leksikal (skalanya beda).
        if self.sbert and self.sbert.available:
            sources = [source for source in sources if source.score >= self.min_score]
        return sources

    def answer(self, query: str) -> AnswerResult:
        started = time.perf_counter()
        sources = self.retrieve(query)

        if not sources:
            elapsed = int((time.perf_counter() - started) * 1000)
            return AnswerResult(
                answer=(
                    "Aku belum menemukan materi yang pas untuk pertanyaan itu. "
                    "Coba pakai kata kunci lain, misalnya nama topik Python-nya. "
                    "Mau mulai dari topik apa?"
                ),
                sources=[],
                status="degraded",
                latency_ms=elapsed,
                model=self.model,
                error="no_retrieval",
            )

        prompt = build_user_prompt(query, sources, self.max_context_chars)
        text, status, usage, error = self.llm.complete(SYSTEM_PROMPT, prompt)

        if status != "ok" or not text:
            text = self._fallback_answer(sources)
            status = "degraded"

        elapsed = int((time.perf_counter() - started) * 1000)
        return AnswerResult(
            answer=text,
            sources=sources,
            status=status,
            latency_ms=elapsed,
            model=self.model,
            usage=usage,
            error=error,
        )

    @staticmethod
    def _fallback_answer(sources: list[Source]) -> str:
        top = sources[0]
        snippet = (top.text or "").strip()[:320]
        return (
            f"Materi yang paling relevan itu bagian {top.section_title} "
            f"di bab {top.chapter_title}. {snippet} "
            "Baca bagian lengkapnya biar alurnya nyambung, lalu coba praktikkan satu contoh kecil. "
            "Mau aku bantu jelaskan bagian mana dulu?"
        )
