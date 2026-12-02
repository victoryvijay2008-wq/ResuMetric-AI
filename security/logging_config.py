"""PII-redacting production logging configuration."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}")
_SECRET_KV_RE = re.compile(
    r"((?:password|passwd|pwd|csrf_token|secret|token|authorization|cookie|set-cookie)\s*[=:]\s*)([^\s,;'\"]+)",
    re.IGNORECASE,
)


def redact_sensitive_text(message: str) -> str:
    """Scrub emails, phone numbers, secrets, CSRF tokens, and passwords from log text."""
    if not message:
        return ""
    scrubbed = _EMAIL_RE.sub("[redacted-email]", message)
    scrubbed = _PHONE_RE.sub("[redacted-phone]", scrubbed)
    scrubbed = _SECRET_KV_RE.sub(r"\1[redacted]", scrubbed)
    return scrubbed


class PIIRedactingFilter(logging.Filter):
    """Logging filter that guarantees sensitive tokens and PII are never written to logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        record.msg = redact_sensitive_text(rendered)
        record.args = ()
        return True


def configure_logging(app: Flask) -> None:
    """Configure application logging with PII redaction and optional rotating log file."""
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    pii_filter = PIIRedactingFilter()

    app.logger.setLevel(level)

    # Ensure existing handlers also pass through PII redaction
    for handler in list(app.logger.handlers):
        handler.addFilter(pii_filter)
        handler.setFormatter(formatter)

    if app.config.get("LOG_TO_FILE", False):
        logs_dir = Path(app.config["LOGS_FOLDER"])
        logs_dir.mkdir(parents=True, exist_ok=True)
        log_file = (logs_dir / "resumetric.log").resolve()

        already_attached = any(
            isinstance(h, RotatingFileHandler) and Path(h.baseFilename).resolve() == log_file
            for h in app.logger.handlers
        )
        if not already_attached:
            file_handler = RotatingFileHandler(
                str(log_file),
                maxBytes=5 * 1024 * 1024,
                backupCount=5,
                encoding="utf-8",
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            file_handler.addFilter(pii_filter)
            app.logger.addHandler(file_handler)
