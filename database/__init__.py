"""SQLite persistence and online backup package for AI Resume Analyzer."""

from database.backup import (
    DatabaseBackupError,
    backup_database,
    restore_database,
    verify_database_integrity,
)
from database.db import (
    DuplicateEmailError,
    clear_history,
    create_user,
    delete_analysis,
    get_analysis_by_id,
    get_dashboard_stats,
    get_user_by_email,
    get_user_by_id,
    init_db,
    list_analyses,
    save_analysis,
)

__all__ = [
    "DatabaseBackupError",
    "DuplicateEmailError",
    "backup_database",
    "clear_history",
    "create_user",
    "delete_analysis",
    "get_analysis_by_id",
    "get_dashboard_stats",
    "get_user_by_email",
    "get_user_by_id",
    "init_db",
    "list_analyses",
    "restore_database",
    "save_analysis",
    "verify_database_integrity",
]
