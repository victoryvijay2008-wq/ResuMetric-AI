"""Environment-separated configuration for ResuMetric AI."""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path
from typing import Mapping

BASE_DIR = Path(__file__).resolve().parent

WEAK_SECRETS = frozenset({
    "",
    "dev",
    "secret",
    "changeme",
    "replace-me",
    "test-secret-key-isolated-do-not-use-in-prod",
    "pytest-secret",
})


def _load_or_create_local_secret(instance_dir: Path) -> str:
    """Load env secret or persist a local dev-only key in instance/.secret_key."""
    env_secret = os.environ.get("AI_RESUME_ANALYZER_SECRET", "").strip()
    if env_secret:
        return env_secret
    instance_dir.mkdir(parents=True, exist_ok=True)
    secret_file = instance_dir / ".secret_key"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


def _parse_int_env(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class BaseConfig:
    """Shared defaults across all environments."""

    APP_NAME = "ResuMetric AI"
    APP_VERSION = "1.2.0"
    ENV_NAME = "base"

    DEBUG = False
    TESTING = False

    UPLOAD_FOLDER = Path(os.environ.get("AI_RESUME_ANALYZER_UPLOADS_DIR") or (BASE_DIR / "uploads"))
    REPORTS_FOLDER = BASE_DIR / "reports"
    INSTANCE_FOLDER = BASE_DIR / "instance"
    BACKUPS_FOLDER = Path(os.environ.get("AI_RESUME_ANALYZER_BACKUPS_DIR") or (INSTANCE_FOLDER / "backups"))
    LOGS_FOLDER = Path(os.environ.get("AI_RESUME_ANALYZER_LOGS_DIR") or (INSTANCE_FOLDER / "logs"))
    DATABASE_PATH = Path(os.environ.get("AI_RESUME_ANALYZER_DB_PATH") or (INSTANCE_FOLDER / "resume_analyzer.db"))

    # Security & upload constraints
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB limit
    ALLOWED_EXTENSIONS = frozenset({"pdf", "docx"})
    DELETE_UPLOADS_AFTER_ANALYSIS = True

    # Input length constraints
    MAX_JOB_DESCRIPTION_CHARS = 20_000
    MAX_RESUME_TEXT_CHARS = 200_000
    MIN_RESUME_TEXT_CHARS = 30

    # Local NLP settings
    SPACY_MODEL = "en_core_web_sm"

    # Session & cookie hardening
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_COOKIE_NAME = "resumetric_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PREFERRED_URL_SCHEME = "http"

    # HSTS (only active in production over HTTPS / trusted proxy)
    ENABLE_HSTS = False
    HSTS_MAX_AGE = 31_536_000  # 1 year

    # Trusted reverse proxy hop count (0 = never trust X-Forwarded-* headers)
    TRUSTED_PROXY_HOPS = 0

    # CSRF & Rate limiting defaults
    CSRF_ENABLED = True
    RATE_LIMIT_ENABLED = True
    UPLOAD_RATE_LIMIT = 10
    UPLOAD_RATE_WINDOW_SECONDS = 60
    AUTH_RATE_LIMIT = 10
    AUTH_RATE_WINDOW_SECONDS = 300
    API_WRITE_RATE_LIMIT = 30
    API_WRITE_RATE_WINDOW_SECONDS = 60

    # Logging
    LOG_TO_FILE = False
    LOG_LEVEL = "INFO"


class DevelopmentConfig(BaseConfig):
    """Local single-user/developer execution over http://127.0.0.1."""

    ENV_NAME = "development"
    DEBUG = False
    SECRET_KEY = _load_or_create_local_secret(BaseConfig.INSTANCE_FOLDER)
    SESSION_COOKIE_SECURE = False
    LOG_TO_FILE = False


class ProductionConfig(BaseConfig):
    """Hardened configuration for production WSGI behind an HTTPS reverse proxy."""

    ENV_NAME = "production"
    DEBUG = False
    TESTING = False

    # Must be supplied explicitly via AI_RESUME_ANALYZER_SECRET (validated at startup)
    SECRET_KEY = os.environ.get("AI_RESUME_ANALYZER_SECRET", "").strip()

    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"
    ENABLE_HSTS = os.environ.get("AI_RESUME_ANALYZER_ENABLE_HSTS", "1") == "1"

    # Explicit reverse-proxy trust (set AI_RESUME_ANALYZER_TRUSTED_PROXIES=1 behind Nginx/Caddy)
    TRUSTED_PROXY_HOPS = max(0, _parse_int_env("AI_RESUME_ANALYZER_TRUSTED_PROXIES", 0))

    # Logging
    LOG_TO_FILE = True
    LOG_LEVEL = os.environ.get("AI_RESUME_ANALYZER_LOG_LEVEL", "INFO").upper()


class TestingConfig(BaseConfig):
    """Isolated configuration for automated test runs."""

    ENV_NAME = "testing"
    TESTING = True
    SECRET_KEY = "test-secret-key-isolated-do-not-use-in-prod"
    SESSION_COOKIE_SECURE = False
    UPLOAD_RATE_LIMIT = 100
    AUTH_RATE_LIMIT = 100
    API_WRITE_RATE_LIMIT = 100
    LOG_TO_FILE = False


# Backwards-compatible alias
Config = DevelopmentConfig


def get_config_class(env_name: str | None = None) -> type[BaseConfig]:
    """Resolve configuration class from AI_RESUME_ANALYZER_ENV."""
    resolved = (env_name or os.environ.get("AI_RESUME_ANALYZER_ENV") or "development").strip().lower()
    mapping: dict[str, type[BaseConfig]] = {
        "production": ProductionConfig,
        "prod": ProductionConfig,
        "testing": TestingConfig,
        "test": TestingConfig,
        "development": DevelopmentConfig,
        "dev": DevelopmentConfig,
    }
    return mapping.get(resolved, DevelopmentConfig)


def validate_runtime_config(cfg: Mapping[str, object]) -> None:
    """Enforce strict production invariants at startup."""
    env_name = str(cfg.get("ENV_NAME", "development")).lower()
    if env_name == "production":
        secret = str(cfg.get("SECRET_KEY") or "").strip()
        if not secret or len(secret) < 32 or secret.lower() in WEAK_SECRETS:
            raise RuntimeError(
                "Production startup aborted: AI_RESUME_ANALYZER_SECRET must be set to a strong "
                "random string of at least 32 characters."
            )
        if not cfg.get("SESSION_COOKIE_SECURE", False):
            raise RuntimeError(
                "Production startup aborted: SESSION_COOKIE_SECURE must be True in production."
            )
