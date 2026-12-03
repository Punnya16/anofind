"""Safely prune old generated cleaned exports (never uploaded source files)."""

import argparse
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .core.config import DATA_DIR
from .db.database import SessionLocal
from .db.models import TransformationHistory


def find_expired(days: int):
    if days < 1:
        raise ValueError("Retention days must be at least 1; use 0 to disable retention.")
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with SessionLocal() as db:
        rows = db.scalars(
            select(TransformationHistory).where(TransformationHistory.created_at < cutoff)
        ).all()
        candidates = []
        for row in rows:
            path = os.path.abspath(row.output_path)
            data_root = os.path.abspath(DATA_DIR)
            if os.path.commonpath((data_root, path)) != data_root or path == data_root:
                continue
            if "cleaned" not in os.path.relpath(os.path.dirname(path), data_root).split(os.sep):
                continue
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            candidates.append((row.id, path, os.path.getsize(path)))
        return candidates


def prune(days: int, apply: bool = False) -> int:
    candidates = find_expired(days)
    total_bytes = sum(size for _, _, size in candidates)
    print(f"Retention window: {days} days; expired cleaned exports: {len(candidates)} ({total_bytes} bytes)")
    for history_id, path, size in candidates:
        print(f"history={history_id} bytes={size} path={path}")
    if not apply or not candidates:
        print("Dry run only. Add --apply and confirm to remove these generated exports.")
        return 0

    expected = f"DELETE {len(candidates)} CLEANED EXPORTS"
    if input(f"Type {expected} to continue: ") != expected:
        print("No files were removed.")
        return 1

    deleted = 0
    with SessionLocal() as db:
        for history_id, path, _ in candidates:
            row = db.get(TransformationHistory, history_id)
            if row is None or os.path.islink(path) or not os.path.isfile(path):
                continue
            os.remove(path)
            db.delete(row)
            deleted += 1
        db.commit()
    print(f"Removed {deleted} generated cleaned exports. Uploaded source files and the database were not touched.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=int(os.getenv("CLEANED_FILE_RETENTION_DAYS", "0")))
    parser.add_argument("--apply", action="store_true", help="request deletion after listing; requires typed confirmation")
    args = parser.parse_args()
    if args.days == 0:
        print("Retention is disabled (CLEANED_FILE_RETENTION_DAYS=0). Choose --days to preview a window.")
        return 0
    return prune(args.days, args.apply)


if __name__ == "__main__":
    raise SystemExit(main())
