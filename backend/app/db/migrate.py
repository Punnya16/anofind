"""One-time, backup-first migration from authenticated to local single-user SQLite."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3

from sqlalchemy import MetaData, create_engine, inspect
from sqlalchemy.engine import Engine


def migrate_legacy_auth_schema(engine: Engine, metadata: MetaData) -> Path | None:
    """Rebuild legacy SQLite tables without account columns, preserving app data.

    A timestamped SQLite backup is created before any replacement. Data is copied
    table by table into the current SQLAlchemy schema using only shared columns;
    `users` and old `owner_id` values are intentionally omitted. The source DB is
    left untouched if the copy or foreign-key check fails.
    """
    if engine.dialect.name != "sqlite":
        return None

    with engine.connect() as connection:
        inspector = inspect(connection)
        table_names = set(inspector.get_table_names())
        legacy = "users" in table_names or any(
            "owner_id" in {column["name"] for column in inspector.get_columns(table)}
            for table in table_names
            if table != "users"
        )
        if not legacy:
            return None
        database_path = connection.exec_driver_sql("PRAGMA database_list").one()[2]

    # In-memory DBs have no file to rebuild; they are only used for isolated tests.
    if not database_path:
        return None
    source_path = Path(database_path)
    suffix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = source_path.with_name(f"{source_path.stem}.pre-single-user-{suffix}{source_path.suffix}")
    temp_path = source_path.with_name(f".{source_path.name}.single-user-migration.tmp")

    source = sqlite3.connect(source_path)
    backup = sqlite3.connect(backup_path)
    try:
        source.backup(backup)
    finally:
        source.close()
        backup.close()

    temp_path.unlink(missing_ok=True)
    destination_engine = create_engine(f"sqlite:///{temp_path}")
    try:
        metadata.create_all(destination_engine)
        destination_engine.dispose()
        old_tables = set()
        with sqlite3.connect(source_path) as source_db, sqlite3.connect(temp_path) as target_db:
            source_db.row_factory = sqlite3.Row
            target_db.execute("PRAGMA foreign_keys=OFF")
            old_tables = {
                row[0]
                for row in source_db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            for table in metadata.sorted_tables:
                if table.name not in old_tables:
                    continue
                old_columns = {
                    row[1]
                    for row in source_db.execute(f'PRAGMA table_info("{table.name}")')
                }
                shared = [column.name for column in table.columns if column.name in old_columns]
                if not shared:
                    continue
                quoted = ", ".join(f'"{name}"' for name in shared)
                placeholders = ", ".join("?" for _ in shared)
                cursor = source_db.execute(f'SELECT {quoted} FROM "{table.name}"')
                while batch := cursor.fetchmany(500):
                    target_db.executemany(
                        f'INSERT INTO "{table.name}" ({quoted}) VALUES ({placeholders})',
                        [tuple(row[name] for name in shared) for row in batch],
                    )
            target_db.commit()
            violations = target_db.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise RuntimeError(f"Single-user migration found foreign-key violations: {violations[:5]}")

        engine.dispose()
        os.replace(temp_path, source_path)
        return backup_path
    except Exception:
        destination_engine.dispose()
        temp_path.unlink(missing_ok=True)
        raise
