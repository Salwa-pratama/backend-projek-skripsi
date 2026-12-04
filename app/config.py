"""Konfigurasi aplikasi, seluruh nilai sensitif dibaca dari environment."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _csv(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


class BaseConfig:
    ENV_NAME = os.getenv("APP_ENV", "development")
    DEBUG = False

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=_int("JWT_ACCESS_MINUTES", 15))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=_int("JWT_REFRESH_DAYS", 7))
    JWT_TOKEN_LOCATION = ["headers"]

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'pyjourney.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    CORS_ORIGINS = _csv("CORS_ORIGINS", "http://localhost:3000")

    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = True
    RATELIMIT_HEADERS_ENABLED = True

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # --- AI ---
    AI_ENABLED = _bool("AI_ENABLED", True)
    AI_TOP_K = _int("AI_TOP_K", 3)
    AI_MIN_SCORE = float(os.getenv("AI_MIN_SCORE", "0.15"))
    AI_MAX_CONTEXT_CHARS = _int("AI_MAX_CONTEXT_CHARS", 1800)
    AI_ARTIFACTS_DIR = str(Path(os.getenv("AI_ARTIFACTS_DIR", BASE_DIR / "training_model" / "output_artifacts")))
    CORPUS_METADATA_PATH = str(
        Path(os.getenv("CORPUS_METADATA_PATH", BASE_DIR / "training_model" / "output_artifacts" / "corpus_metadata_v2.json"))
    )
    CORPUS_SOURCE_DIR = os.getenv(
        "CORPUS_SOURCE_DIR", str(BASE_DIR.parent / "frontend" / "content" / "corpus")
    )
    SBERT_PRELOAD = _bool("SBERT_PRELOAD", False)

    # Dukung nama env lama dari .env training (BASE_URL / MODEL / API_KEY_LLM_SERVER).
    LLM_BASE_URL = (os.getenv("LLM_BASE_URL") or os.getenv("BASE_URL") or "").strip().rstrip("/")
    LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("API_KEY_LLM_SERVER") or ""
    LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("MODEL") or "qwen3-4b"
    LLM_TIMEOUT_SECONDS = _int("LLM_TIMEOUT_SECONDS", 30)
    LLM_MAX_RETRIES = _int("LLM_MAX_RETRIES", 1)
    LLM_MOCK = _bool("LLM_MOCK", False)

    # --- OpenAPI / Swagger ---
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/api"
    OPENAPI_SWAGGER_UI_PATH = "/docs"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/"
    API_TITLE = "PyJourney API"
    API_VERSION = "1.0.0"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite://")
    SQLALCHEMY_ENGINE_OPTIONS = {}
    JWT_SECRET_KEY = "test-jwt-secret-yang-cukup-panjang-32"
    RATELIMIT_ENABLED = False
    AI_ENABLED = False
    LLM_MOCK = True


class ProductionConfig(BaseConfig):
    DEBUG = False


_CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None):
    key = (name or os.getenv("APP_ENV", "development")).lower()
    return _CONFIGS.get(key, DevelopmentConfig)


def validate_production(config) -> None:
    """Cegah produksi jalan dengan secret default."""
    problems = []
    if config.get("SECRET_KEY", "").startswith("dev-"):
        problems.append("SECRET_KEY")
    if config.get("JWT_SECRET_KEY", "").startswith("dev-"):
        problems.append("JWT_SECRET_KEY")
    if not config.get("LLM_API_KEY"):
        problems.append("LLM_API_KEY")
    if problems:
        raise RuntimeError(f"Konfigurasi produksi belum aman: {', '.join(problems)}")
