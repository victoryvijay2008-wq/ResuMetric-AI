"""SQLite database operations with user accounts and strict per-user data isolation."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class DuplicateEmailError(Exception):
    """Raised when attempting to register an already existing email."""


def _connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | str) -> None:
    """Initialize SQLite schema, enable WAL concurrency mode, and migrate safely."""
    with _connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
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

        # Safe non-destructive migration for existing databases lacking user_id
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)").fetchall()}
        if "user_id" not in cols:
            conn.execute("ALTER TABLE analyses ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_analyses_user_id ON analyses(user_id)")
        conn.commit()


# ------------------------------------------------------------------
# User Account Operations
# ------------------------------------------------------------------
def create_user(db_path: Path | str, full_name: str, email: str, password_hash: str) -> int:
    """Create a new user account and return its integer ID."""
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    clean_email = email.strip().lower()
    clean_name = full_name.strip()[:80]
    try:
        with _connect(db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO users (email, full_name, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (clean_email, clean_name, password_hash, created_at),
            )
            conn.commit()
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise DuplicateEmailError("An account with this email already exists.") from exc


def get_user_by_email(db_path: Path | str, email: str) -> dict[str, Any] | None:
    """Fetch user record including password_hash for login verification."""
    clean_email = email.strip().lower()
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, full_name, password_hash, created_at FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "full_name": row["full_name"],
        "password_hash": row["password_hash"],
        "created_at": row["created_at"],
    }


def get_user_by_id(db_path: Path | str, user_id: int) -> dict[str, Any] | None:
    """Fetch safe public user profile (without password_hash) by ID."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, full_name, created_at FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "full_name": row["full_name"],
        "created_at": row["created_at"],
    }


# ------------------------------------------------------------------
# Per-User Analysis History Operations
# ------------------------------------------------------------------
def save_analysis(db_path: Path | str, analysis: dict[str, Any], user_id: int) -> int:
    """Persist an analysis result scoped to user_id and return the created row ID."""
    doc = analysis.get("document", {})
    match = analysis.get("job_match", {})
    ats = analysis.get("ats", {})
    sections = analysis.get("sections", {})
    summary_eval = ats.get("summary_evaluation", {})

    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    matched_count = len(match.get("matched_technical_skills", []))
    missing_count = len(match.get("missing_core_skills", [])) + len(match.get("missing_secondary_skills", []))

    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO analyses (
                user_id, created_at, file_name, file_type, target_role_id, target_role_title,
                has_custom_jd, ats_score, match_score, tfidf_similarity, skill_match_score,
                quality_grade, word_count, summary_score, experience_detected,
                education_detected, matched_skills_count, missing_skills_count, result_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                created_at,
                str(doc.get("file_name", "resume"))[:180],
                str(doc.get("file_type", "PDF"))[:16],
                str(match.get("target_role_id", "software-engineer"))[:80],
                str(match.get("target_role_title", "Software Engineer"))[:120],
                1 if match.get("has_custom_jd") else 0,
                float(ats.get("total_score", 0.0)),
                float(match.get("overall_match_score", 0.0)),
                float(match.get("tfidf_cosine_similarity", 0.0)),
                float(match.get("skill_match_score", 0.0)),
                str(ats.get("grade", "N/A"))[:32],
                int(doc.get("word_count", 0)),
                float(summary_eval.get("score", 0.0)),
                1 if sections.get("experience_detected") else 0,
                1 if sections.get("education_detected") else 0,
                int(matched_count),
                int(missing_count),
                json.dumps(analysis, ensure_ascii=False),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def _row_to_summary(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "created_at": row["created_at"],
        "file_name": row["file_name"],
        "file_type": row["file_type"],
        "target_role_id": row["target_role_id"],
        "target_role_title": row["target_role_title"],
        "has_custom_jd": bool(row["has_custom_jd"]),
        "ats_score": row["ats_score"],
        "match_score": row["match_score"],
        "tfidf_similarity": row["tfidf_similarity"],
        "skill_match_score": row["skill_match_score"],
        "quality_grade": row["quality_grade"],
        "word_count": row["word_count"],
        "summary_score": row["summary_score"],
        "experience_detected": bool(row["experience_detected"]),
        "education_detected": bool(row["education_detected"]),
        "matched_skills_count": row["matched_skills_count"],
        "missing_skills_count": row["missing_skills_count"],
    }


def list_analyses(
    db_path: Path | str,
    user_id: int,
    limit: int = 50,
    role_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Return recent analysis history rows belonging strictly to user_id."""
    safe_limit = max(1, min(int(limit), 200))
    with _connect(db_path) as conn:
        if role_filter and role_filter.strip():
            rows = conn.execute(
                """
                SELECT * FROM analyses
                WHERE user_id = ? AND target_role_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(user_id), role_filter.strip(), safe_limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM analyses
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(user_id), safe_limit),
            ).fetchall()
    return [_row_to_summary(r) for r in rows]


def get_analysis_by_id(db_path: Path | str, analysis_id: int, user_id: int) -> dict[str, Any] | None:
    """Return full stored analysis record ONLY if owned by user_id."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id = ? AND user_id = ?",
            (int(analysis_id), int(user_id)),
        ).fetchone()
    if row is None:
        return None
    record = _row_to_summary(row)
    record["analysis"] = json.loads(row["result_json"])
    return record


def delete_analysis(db_path: Path | str, analysis_id: int, user_id: int) -> bool:
    """Delete an analysis record ONLY if owned by user_id."""
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM analyses WHERE id = ? AND user_id = ?",
            (int(analysis_id), int(user_id)),
        )
        conn.commit()
        return cursor.rowcount > 0


def clear_history(db_path: Path | str, user_id: int) -> int:
    """Delete all analysis history records belonging to user_id."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM analyses WHERE user_id = ?", (int(user_id),))
        conn.commit()
        return int(cursor.rowcount)


def get_dashboard_stats(db_path: Path | str, user_id: int | None) -> dict[str, Any]:
    """Compute per-user aggregate metrics (never exposes cross-user data)."""
    if user_id is None:
        return {
            "total_analyses": 0,
            "avg_ats_score": 0.0,
            "avg_match_score": 0.0,
            "best_ats_score": 0.0,
            "latest_id": None,
        }
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_analyses,
                ROUND(AVG(ats_score), 1) AS avg_ats_score,
                ROUND(AVG(match_score), 1) AS avg_match_score,
                ROUND(MAX(ats_score), 1) AS best_ats_score
            FROM analyses
            WHERE user_id = ?
            """,
            (int(user_id),),
        ).fetchone()
        latest = conn.execute(
            "SELECT id FROM analyses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (int(user_id),),
        ).fetchone()
    return {
        "total_analyses": int(row["total_analyses"] or 0),
        "avg_ats_score": float(row["avg_ats_score"] or 0.0),
        "avg_match_score": float(row["avg_match_score"] or 0.0),
        "best_ats_score": float(row["best_ats_score"] or 0.0),
        "latest_id": int(latest["id"]) if latest else None,
    }
