"""Tests for production config, secret enforcement, HSTS, ProxyFix, WAL mode, backups, and PII-safe logging."""

from __future__ import annotations

import logging
import secrets
import sqlite3
from pathlib import Path

import pytest

from app import create_app
from config import DevelopmentConfig, ProductionConfig, TestingConfig, get_config_class
from database.backup import (
    DatabaseBackupError,
    backup_database,
    restore_database,
    verify_database_integrity,
)
from database.db import create_user, init_db, list_analyses, save_analysis
from security.auth import hash_password
from security.logging_config import redact_sensitive_text
from tests.conftest import extract_csrf


def test_environment_config_separation():
    assert get_config_class("development") is DevelopmentConfig
    assert get_config_class("production") is ProductionConfig
    assert get_config_class("testing") is TestingConfig
    assert DevelopmentConfig.SESSION_COOKIE_SECURE is False
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    assert ProductionConfig.PREFERRED_URL_SCHEME == "https"


def test_production_requires_strong_secret_key(tmp_path: Path):
    # Missing secret -> RuntimeError
    with pytest.raises(RuntimeError, match="AI_RESUME_ANALYZER_SECRET"):
        create_app({
            "ENV_NAME": "production",
            "SECRET_KEY": "",
            "SESSION_COOKIE_SECURE": True,
            "UPLOAD_FOLDER": tmp_path / "uploads",
            "REPORTS_FOLDER": tmp_path / "reports",
            "INSTANCE_FOLDER": tmp_path / "instance",
            "BACKUPS_FOLDER": tmp_path / "backups",
            "LOGS_FOLDER": tmp_path / "logs",
            "DATABASE_PATH": tmp_path / "prod.db",
        })

    # Short / weak secret -> RuntimeError
    with pytest.raises(RuntimeError, match="AI_RESUME_ANALYZER_SECRET"):
        create_app({
            "ENV_NAME": "production",
            "SECRET_KEY": "too-short-secret",
            "SESSION_COOKIE_SECURE": True,
            "UPLOAD_FOLDER": tmp_path / "uploads",
            "REPORTS_FOLDER": tmp_path / "reports",
            "INSTANCE_FOLDER": tmp_path / "instance",
            "BACKUPS_FOLDER": tmp_path / "backups",
            "LOGS_FOLDER": tmp_path / "logs",
            "DATABASE_PATH": tmp_path / "prod.db",
        })

    # SESSION_COOKIE_SECURE=False in production -> RuntimeError
    with pytest.raises(RuntimeError, match="SESSION_COOKIE_SECURE"):
        create_app({
            "ENV_NAME": "production",
            "SECRET_KEY": secrets.token_hex(32),
            "SESSION_COOKIE_SECURE": False,
            "UPLOAD_FOLDER": tmp_path / "uploads",
            "REPORTS_FOLDER": tmp_path / "reports",
            "INSTANCE_FOLDER": tmp_path / "instance",
            "BACKUPS_FOLDER": tmp_path / "backups",
            "LOGS_FOLDER": tmp_path / "logs",
            "DATABASE_PATH": tmp_path / "prod.db",
        })


def test_production_secure_cookie_and_hsts_over_https(tmp_path: Path):
    app = create_app({
        "ENV_NAME": "production",
        "SECRET_KEY": secrets.token_hex(32),
        "SESSION_COOKIE_SECURE": True,
        "ENABLE_HSTS": True,
        "TRUSTED_PROXY_HOPS": 1,
        "LOG_TO_FILE": True,
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path / "instance",
        "BACKUPS_FOLDER": tmp_path / "backups",
        "LOGS_FOLDER": tmp_path / "logs",
        "DATABASE_PATH": tmp_path / "prod.db",
    })
    c = app.test_client()
    resp = c.get("/login", headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.10"})
    assert resp.status_code == 200
    assert "max-age=31536000; includeSubDomains" in resp.headers.get("Strict-Transport-Security", "")
    set_cookie = resp.headers.get("Set-Cookie", "")
    assert "Secure" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie


def test_untrusted_forwarded_headers_ignored_when_proxy_hops_zero(tmp_path: Path):
    app = create_app({
        "ENV_NAME": "production",
        "SECRET_KEY": secrets.token_hex(32),
        "SESSION_COOKIE_SECURE": True,
        "TRUSTED_PROXY_HOPS": 0,
        "LOG_TO_FILE": False,
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path / "instance",
        "BACKUPS_FOLDER": tmp_path / "backups",
        "LOGS_FOLDER": tmp_path / "logs",
        "DATABASE_PATH": tmp_path / "prod.db",
    })
    with app.test_request_context(
        "/login",
        headers={"X-Forwarded-For": "198.51.100.99", "X-Forwarded-Proto": "https"},
        environ_base={"REMOTE_ADDR": "10.0.0.5"},
    ):
        from flask import request
        assert request.remote_addr == "10.0.0.5"
        assert request.is_secure is False


def test_sqlite_wal_mode_and_backup_restore(tmp_path: Path):
    db_path = tmp_path / "wal_test.db"
    init_db(db_path)

    info = verify_database_integrity(db_path)
    assert info["integrity"] == "ok"
    assert info["journal_mode"].lower() == "wal"

    uid = create_user(db_path, "Backup User", "backup@example.com", hash_password("BackupPass123"))
    sample_analysis = {
        "document": {"file_name": "cv.pdf", "file_type": "PDF", "word_count": 320},
        "job_match": {
            "target_role_id": "python-developer",
            "target_role_title": "Python Developer",
            "has_custom_jd": False,
            "overall_match_score": 72.0,
            "tfidf_cosine_similarity": 35.0,
            "skill_match_score": 80.0,
            "matched_technical_skills": ["Python"],
            "missing_core_skills": [],
            "missing_secondary_skills": [],
        },
        "ats": {"total_score": 78.0, "grade": "B+", "summary_evaluation": {"score": 8.0}},
        "sections": {"experience_detected": True, "education_detected": True},
    }
    save_analysis(db_path, sample_analysis, user_id=uid)

    backup_dir = tmp_path / "backups"
    bak_file = backup_database(db_path, backup_dir, label="test")
    assert bak_file.exists()

    # Simulate deleting records and restoring from verified backup
    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM analyses")
        conn.commit()
    assert list_analyses(db_path, user_id=uid) == []

    res = restore_database(bak_file, db_path, safety_backup_dir=backup_dir)
    assert res["verified"]["analyses_count"] == 1
    assert res["safety_snapshot"] is not None
    assert len(list_analyses(db_path, user_id=uid)) == 1

    # Corrupted backup rejected cleanly
    bad_file = tmp_path / "corrupt.db"
    bad_file.write_bytes(b"not-a-sqlite-db")
    with pytest.raises(DatabaseBackupError):
        restore_database(bad_file, db_path, safety_backup_dir=backup_dir)


def test_pii_redaction_and_production_file_logging(tmp_path: Path):
    scrubbed = redact_sensitive_text(
        "Failed for alice@example.com phone 555-123-4567 password=MySecret99 csrf_token=abcXYZ"
    )
    assert "alice@example.com" not in scrubbed
    assert "555-123-4567" not in scrubbed
    assert "MySecret99" not in scrubbed
    assert "abcXYZ" not in scrubbed

    logs_dir = tmp_path / "logs"
    app = create_app({
        "ENV_NAME": "production",
        "SECRET_KEY": secrets.token_hex(32),
        "SESSION_COOKIE_SECURE": True,
        "LOG_TO_FILE": True,
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path / "instance",
        "BACKUPS_FOLDER": tmp_path / "backups",
        "LOGS_FOLDER": logs_dir,
        "DATABASE_PATH": tmp_path / "prod_log.db",
    })
    c = app.test_client()
    csrf = extract_csrf(c.get("/register").get_data(as_text=True))
    c.post(
        "/register",
        data={
            "csrf_token": csrf,
            "full_name": "Log Tester",
            "email": "logtester@example.com",
            "password": "LogPassword123",
            "confirm_password": "LogPassword123",
        },
        headers={"X-Forwarded-Proto": "https"},
    )
    for h in app.logger.handlers:
        h.flush()

    log_content = (logs_dir / "resumetric.log").read_text(encoding="utf-8")
    assert "auth.register_success" in log_content
    assert "logtester@example.com" not in log_content
    assert "LogPassword123" not in log_content
    assert csrf not in log_content
    # Clean up file handlers so tmp_path unlocks cleanly on Windows
    for h in list(app.logger.handlers):
        if isinstance(h, logging.FileHandler):
            h.close()
            app.logger.removeHandler(h)


def test_wsgi_module_creates_production_app_with_env_secret(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AI_RESUME_ANALYZER_ENV", "production")
    monkeypatch.setenv("AI_RESUME_ANALYZER_SECRET", secrets.token_hex(32))

    import importlib
    import config
    import wsgi

    importlib.reload(config)
    importlib.reload(wsgi)
    prod_app = create_app(config.ProductionConfig)
    assert prod_app.config["ENV_NAME"] == "production"
    assert prod_app.config["SESSION_COOKIE_SECURE"] is True
