"""Klien LLM Qwen (OpenAI-compatible) dengan timeout, retry, dan circuit breaker."""

import logging
import random
import time

import httpx

logger = logging.getLogger(__name__)

FAILURE_THRESHOLD = 5
OPEN_SECONDS = 60


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: int = 30,
        max_retries: int = 1,
        mock: bool = False,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout_seconds
        self.max_retries = max(0, max_retries)
        self.mock = mock or not self.base_url or not self.api_key
        self._failures = 0
        self._open_until = 0.0

    def complete(self, system_prompt: str, user_prompt: str) -> tuple[str, str, dict, str | None]:
        """Return (text, status, usage, error). status: ok | degraded | error."""
        if self.mock:
            return self._mock_answer(user_prompt), "degraded", {}, "llm_mock"

        if time.monotonic() < self._open_until:
            return "", "degraded", {}, "circuit_open"

        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": 400,
            "temperature": 0.7,
            "top_p": 0.9,
            # Qwen3 adalah model thinking: tanpa flag ini seluruh token habis
            # untuk reasoning_content dan content final kosong.
            "chat_template_kwargs": {"enable_thinking": False},
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"
        timeout = httpx.Timeout(self.timeout, connect=5.0, write=10.0, pool=5.0)
        last_error = None

        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(url, headers=headers, json=body)
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"upstream {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                response.raise_for_status()
                data = response.json()
                content = (data["choices"][0]["message"].get("content") or "").strip()
                if not content:
                    raise ValueError("LLM mengembalikan content kosong")
                usage = data.get("usage") or {}
                self._failures = 0
                return content, "ok", usage, None
            except Exception as exc:  # noqa: BLE001 - semua kegagalan diperlakukan sama
                last_error = exc
                logger.warning("LLM attempt %s gagal: %s", attempt + 1, exc)
                if attempt < self.max_retries:
                    time.sleep(0.4 + random.uniform(0, 0.3))

        self._failures += 1
        if self._failures >= FAILURE_THRESHOLD:
            self._open_until = time.monotonic() + OPEN_SECONDS
            logger.error("circuit breaker LLM terbuka %ss", OPEN_SECONDS)
        return "", "error", {}, str(last_error)

    @staticmethod
    def _mock_answer(user_prompt: str) -> str:
        return (
            "Oke, itu pertanyaan bagus. Dari materi yang ada, intinya kamu perlu paham "
            "alur eksekusinya dulu, baru pelan-pelan coba contoh kecilnya sendiri. "
            "Coba tulis satu contoh sederhana dan jalankan, lalu lihat apa yang berubah. "
            "Mau coba jelaskan dengan bahasamu sendiri setelah itu?"
        )
