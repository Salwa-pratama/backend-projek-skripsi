FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Core saja: cukup untuk API, auth, chat, migrasi, dan fallback retrieval leksikal.
COPY requirements.txt ./
RUN pip install --retries 10 --timeout 120 -r requirements.txt

COPY . .

ARG APP_UID=1000
ARG APP_GID=1000
RUN groupadd -g "${APP_GID}" appuser 2>/dev/null || true \
    && useradd -m -u "${APP_UID}" -g "${APP_GID}" appuser 2>/dev/null || true \
    && chown -R appuser:appuser /app

USER appuser
EXPOSE 5000
CMD ["gunicorn", "--preload", "-w", "2", "-k", "gthread", "--threads", "4", "-b", "0.0.0.0:5000", "wsgi:app"]

# ---------------------------------------------------------------------------
# Stage AI: torch CPU + sentence-transformers untuk retrieval SBERT asli.
# Build dengan target "ai" (lihat README). Default build tetap stage ini.
# Devcontainer memakai target "base" agar build cepat dan tidak bergantung
# pada unduhan torch 178 MB.
# ---------------------------------------------------------------------------
FROM base AS ai

USER root
COPY requirements-ai.txt ./
RUN pip install --retries 10 --timeout 120 torch==2.6.0 \
        --index-url https://download.pytorch.org/whl/cpu \
    && pip install --retries 10 --timeout 120 -r requirements-ai.txt
USER appuser
