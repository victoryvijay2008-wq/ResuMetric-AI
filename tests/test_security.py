"""Comprehensive security tests for authentication, Argon2id, authorization/IDOR, CSRF, rate limits, and headers."""

from __future__ import annotations

import io
import sqlite3
from pathlib import Path

from app import create_app
from database.db import get_user_by_email, init_db
from tests.conftest import STRONG_PYTHON_RESUME_TEXT, build_pdf_bytes, extract_csrf, register_and_login


def test_argon2id_password_hashing_and_registration_validation(test_app):
    client = test_app.test_client()
    token = extract_csrf(client.get("/register").get_data(as_text=True))

    # Reject weak password
    weak_resp = client.post(
        "/register",
        data={
            "csrf_token": token,
            "full_name": "Weak User",
            "email": "weak@example.com",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert weak_resp.status_code == 400
    assert get_user_by_email(Path(test_app.config["DATABASE_PATH"]), "weak@example.com") is None

    # Successful registration stores Argon2id hash (never plaintext)
    ok_resp = client.post(
        "/register",
        data={
            "csrf_token": token,
            "full_name": "Alice Security",
            "email": "alice@example.com",
            "password": "StrongPassword99",
            "confirm_password": "StrongPassword99",
        },
        follow_redirects=False,
    )
    assert ok_resp.status_code == 302
    user = get_user_by_email(Path(test_app.config["DATABASE_PATH"]), "alice@example.com")
    assert user is not None
    assert user["password_hash"].startswith("$argon2id$")
    assert "StrongPassword99" not in user["password_hash"]

    # Duplicate email rejected cleanly
    client2 = test_app.test_client()
    token2 = extract_csrf(client2.get("/register").get_data(as_text=True))
    dup = client2.post(
        "/register",
        data={
            "csrf_token": token2,
            "full_name": "Alice Two",
            "email": "ALICE@example.com",
            "password": "StrongPassword99",
            "confirm_password": "StrongPassword99",
        },
    )
    assert dup.status_code == 409


def test_login_logout_and_open_redirect_protection(test_app):
    c1 = test_app.test_client()
    csrf1 = register_and_login(c1, "Bob Login", "bob@example.com", "BobSecret123")

    # Logout clears session
    out = c1.post("/logout", data={"csrf_token": csrf1}, follow_redirects=False)
    assert out.status_code == 302
    assert c1.get("/analyze").status_code == 302
    assert c1.get("/api/history").status_code == 401

    # Wrong password returns 401 with generic message
    login_csrf = extract_csrf(c1.get("/login").get_data(as_text=True))
    bad = c1.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "bob@example.com", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401
    assert "Invalid email or password." in bad.get_data(as_text=True)

    # Open redirect attempt blocked on login
    ok = c1.post(
        "/login",
        data={
            "csrf_token": login_csrf,
            "email": "bob@example.com",
            "password": "BobSecret123",
            "next": "https://evil.example.com/phish",
        },
        follow_redirects=False,
    )
    assert ok.status_code == 302
    assert ok.headers["Location"].endswith("/analyze")


def test_unauthenticated_access_blocked(client):
    for page in ("/analyze", "/results", "/results/1", "/skills-gap", "/skills-gap/1", "/history"):
        resp = client.get(page, follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    for api_get in ("/api/history", "/api/analysis/1", "/api/report/1/download"):
        resp = client.get(api_get)
        assert resp.status_code == 401


def test_user_isolation_and_idor_prevention(test_app):
    user_a = test_app.test_client()
    csrf_a = register_and_login(user_a, "User Alpha", "alpha@example.com", "AlphaPass123")

    user_b = test_app.test_client()
    csrf_b = register_and_login(user_b, "User Beta", "beta@example.com", "BetaPass123")

    pdf_bytes = build_pdf_bytes(STRONG_PYTHON_RESUME_TEXT)
    up_a = user_a.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(pdf_bytes), "alpha_resume.pdf"), "target_role": "python-developer"},
        headers={"X-CSRFToken": csrf_a},
        content_type="multipart/form-data",
    )
    assert up_a.status_code == 200
    aid = up_a.get_json()["analysis_id"]

    # User B cannot view, download, or delete User A's analysis
    assert user_b.get(f"/results/{aid}").status_code == 404
    assert user_b.get(f"/skills-gap/{aid}").status_code == 404
    assert user_b.get(f"/api/analysis/{aid}").status_code == 404
    assert user_b.get(f"/api/report/{aid}/download?format=pdf").status_code == 404
    assert user_b.delete(f"/api/history/{aid}", headers={"X-CSRFToken": csrf_b}).status_code == 404

    # User B's history list and clear_history must not affect User A
    assert user_b.get("/api/history").get_json()["records"] == []
    clr_b = user_b.post("/api/history/clear", headers={"X-CSRFToken": csrf_b})
    assert clr_b.status_code == 200
    assert clr_b.get_json()["removed_count"] == 0

    # User A still owns and sees their analysis
    assert len(user_a.get("/api/history").get_json()["records"]) == 1
    assert user_a.get(f"/api/analysis/{aid}").status_code == 200


def test_csrf_protection_blocks_missing_forged_and_cross_origin(auth_client):
    client, csrf_token = auth_client
    pdf_bytes = build_pdf_bytes(STRONG_PYTHON_RESUME_TEXT)

    # Missing CSRF token on upload API -> 403
    r_missing = client.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(pdf_bytes), "r.pdf"), "target_role": "python-developer"},
        content_type="multipart/form-data",
    )
    assert r_missing.status_code == 403

    # Forged CSRF token on history clear -> 403
    r_forged = client.post("/api/history/clear", headers={"X-CSRFToken": "forged-token"})
    assert r_forged.status_code == 403

    # Cross-origin Origin header even with valid token -> 403
    r_origin = client.post(
        "/api/history/clear",
        headers={"X-CSRFToken": csrf_token, "Origin": "https://attacker.example"},
    )
    assert r_origin.status_code == 403

    # Missing CSRF on logout -> 403
    r_logout = client.post("/logout")
    assert r_logout.status_code == 403


def test_rate_limiting_on_auth_and_upload(tmp_path: Path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "rate-limit-test-secret",
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path / "instance",
        "DATABASE_PATH": tmp_path / "instance" / "rl.db",
        "AUTH_RATE_LIMIT": 3,
        "AUTH_RATE_WINDOW_SECONDS": 60,
        "UPLOAD_RATE_LIMIT": 2,
        "UPLOAD_RATE_WINDOW_SECONDS": 60,
    })
    c = app.test_client()
    csrf = register_and_login(c, "Rate User", "rate@example.com", "RatePass123")

    # Upload limit = 2; 3rd upload returns 429 with Retry-After
    pdf_bytes = build_pdf_bytes(STRONG_PYTHON_RESUME_TEXT)
    for _ in range(2):
        ok = c.post(
            "/api/analyze",
            data={"resume": (io.BytesIO(pdf_bytes), "rl.pdf"), "target_role": "python-developer"},
            headers={"X-CSRFToken": csrf},
            content_type="multipart/form-data",
        )
        assert ok.status_code == 200

    blocked_upload = c.post(
        "/api/analyze",
        data={"resume": (io.BytesIO(pdf_bytes), "rl.pdf"), "target_role": "python-developer"},
        headers={"X-CSRFToken": csrf},
        content_type="multipart/form-data",
    )
    assert blocked_upload.status_code == 429
    assert "Retry-After" in blocked_upload.headers

    # Auth rate limit = 3 (already used 1 for register above -> 2 more allowed, 3rd blocked)
    c2 = app.test_client()
    login_csrf = extract_csrf(c2.get("/login").get_data(as_text=True))
    for _ in range(2):
        r = c2.post("/login", data={"csrf_token": login_csrf, "email": "rate@example.com", "password": "bad"})
        assert r.status_code == 401
    blocked_login = c2.post("/login", data={"csrf_token": login_csrf, "email": "rate@example.com", "password": "bad"})
    assert blocked_login.status_code == 429


def test_security_headers_cookie_flags_and_legacy_migration(tmp_path: Path):
    # Create a legacy pre-auth database without user_id column and with 1 existing row
    legacy_db = tmp_path / "legacy.db"
    with sqlite3.connect(legacy_db) as conn:
        conn.execute(
            """
            CREATE TABLE analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                target_role_id TEXT NOT NULL,
                target_role_title TEXT NOT NULL,
                has_custom_jd INTEGER NOT NULL DEFAULT 0,
                ats_score REAL NOT NULL,
                match_score REAL NOT NULL,
                tfidf_similarity REAL NOT NULL,
                skill_match_score REAL NOT NULL,
                quality_grade TEXT NOT NULL,
                word_count INTEGER NOT NULL,
                summary_score REAL NOT NULL,
                experience_detected INTEGER NOT NULL DEFAULT 0,
                education_detected INTEGER NOT NULL DEFAULT 0,
                matched_skills_count INTEGER NOT NULL DEFAULT 0,
                missing_skills_count INTEGER NOT NULL DEFAULT 0,
                result_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO analyses (
                created_at, file_name, file_type, target_role_id, target_role_title,
                has_custom_jd, ats_score, match_score, tfidf_similarity, skill_match_score,
                quality_grade, word_count, summary_score, result_json
            ) VALUES ('2026-01-01', 'legacy_resume.pdf', 'PDF', 'python-developer', 'Python Developer', 0, 70, 50, 20, 60, 'B', 300, 8, '{}')
            """
        )
        conn.commit()

    init_db(legacy_db)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "hdr-secret",
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "REPORTS_FOLDER": tmp_path / "reports",
        "INSTANCE_FOLDER": tmp_path,
        "DATABASE_PATH": legacy_db,
    })
    c = app.test_client()
    register_and_login(c, "Migrated Checker", "m@example.com", "MigratePass123")

    # Legacy row #1 is preserved in SQLite, but inaccessible to new users via HTTP
    with sqlite3.connect(legacy_db) as conn:
        count = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        assert count == 1
    assert c.get("/api/analysis/1").status_code == 404

    resp = c.get("/analyze")
    assert resp.status_code == 200
    assert "default-src 'self'" in resp.headers.get("Content-Security-Policy", "")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "no-store" in resp.headers.get("Cache-Control", "")
    set_cookie = resp.headers.get("Set-Cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie
