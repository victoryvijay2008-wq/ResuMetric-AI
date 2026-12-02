"""CLI tool for online SQLite backups, verification, and safe restore."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import BaseConfig  # noqa: E402
from database.backup import (  # noqa: E402
    DatabaseBackupError,
    backup_database,
    restore_database,
    verify_database_integrity,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="ResuMetric AI SQLite Backup & Restore CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bak = sub.add_parser("backup", help="Create a verified online SQLite backup")
    p_bak.add_argument("--db", default=str(BaseConfig.DATABASE_PATH), help="Source SQLite DB path")
    p_bak.add_argument("--out-dir", default=str(BaseConfig.BACKUPS_FOLDER), help="Backup output directory")
    p_bak.add_argument("--label", default="", help="Optional backup filename label")

    p_ver = sub.add_parser("verify", help="Verify SQLite DB integrity and row counts")
    p_ver.add_argument("--file", default=str(BaseConfig.DATABASE_PATH), help="SQLite DB file to verify")

    p_res = sub.add_parser("restore", help="Restore SQLite DB from a verified backup")
    p_res.add_argument("--file", required=True, help="Backup SQLite file path")
    p_res.add_argument("--db", default=str(BaseConfig.DATABASE_PATH), help="Target SQLite DB path")

    args = parser.parse_args()
    try:
        if args.command == "backup":
            out = backup_database(args.db, args.out_dir, label=args.label or None)
            info = verify_database_integrity(out)
            print(json.dumps({"ok": True, "backup_file": str(out), **info}, indent=2))
            return 0
        if args.command == "verify":
            info = verify_database_integrity(args.file)
            print(json.dumps({"ok": True, "file": args.file, **info}, indent=2))
            return 0
        if args.command == "restore":
            result = restore_database(args.file, args.db)
            print(json.dumps({"ok": True, **result}, indent=2))
            return 0
    except DatabaseBackupError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
