"""Safe WAL-aware online SQLite backup, verification, and restore utilities."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class DatabaseBackupError(Exception):
    """Raised when backup verification or restore fails."""


def verify_database_integrity(db_path: Path | str) -> dict[str, Any]:
    """Run SQLite PRAGMA integrity_check and return table counts."""
    path = Path(db_path)
    if not path.exists() or not path.is_file():
        raise DatabaseBackupError(f"Database file not found: {path}")

    try:
        conn = sqlite3.connect(str(path), timeout=15.0)
        try:
            check = conn.execute("PRAGMA integrity_check").fetchone()
            if not check or str(check[0]).lower() != "ok":
                raise DatabaseBackupError(f"SQLite integrity_check failed: {check}")
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] if "users" in tables else 0
            analyses_count = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] if "analyses" in tables else 0
            journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        raise DatabaseBackupError(f"Invalid or corrupted SQLite database: {exc}") from exc

    return {
        "integrity": "ok",
        "journal_mode": str(journal_mode),
        "users_count": int(users_count),
        "analyses_count": int(analyses_count),
    }


def backup_database(
    source_db: Path | str,
    backup_dir: Path | str,
    label: str | None = None,
) -> Path:
    """Create an online consistent SQLite backup using sqlite3.Connection.backup()."""
    src = Path(source_db)
    if not src.exists() or not src.is_file():
        raise DatabaseBackupError(f"Source database does not exist: {src}")

    dest_dir = Path(backup_dir).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    suffix = f"_{label.strip()}" if label and label.strip() else ""
    out_path = (dest_dir / f"resume_analyzer_{ts}{suffix}.db").resolve()
    if out_path.parent != dest_dir:
        raise DatabaseBackupError("Invalid backup destination path.")

    src_conn = sqlite3.connect(str(src), timeout=15.0)
    dst_conn = sqlite3.connect(str(out_path), timeout=15.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    verify_database_integrity(out_path)
    return out_path


def restore_database(
    backup_file: Path | str,
    target_db: Path | str,
    safety_backup_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Verify backup integrity, snapshot current DB if present, and restore safely."""
    backup_path = Path(backup_file).resolve()
    target_path = Path(target_db).resolve()

    info = verify_database_integrity(backup_path)
    safety_snapshot: str | None = None

    if target_path.exists():
        snap_dir = Path(safety_backup_dir) if safety_backup_dir else target_path.parent / "backups"
        safety_path = backup_database(target_path, snap_dir, label="pre_restore")
        safety_snapshot = str(safety_path)

    target_path.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(backup_path), timeout=15.0)
    dst_conn = sqlite3.connect(str(target_path), timeout=15.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA journal_mode = WAL")
        dst_conn.execute("PRAGMA synchronous = NORMAL")
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    post_info = verify_database_integrity(target_path)
    return {
        "restored_from": str(backup_path),
        "target_db": str(target_path),
        "safety_snapshot": safety_snapshot,
        "verified": post_info,
        "source_verified": info,
    }
