import sqlite3

from sqlalchemy import create_engine

import app.db.models  # populate Base.metadata for the schema under test
from app.db.database import Base
from app.db.migrate import migrate_legacy_auth_schema


def test_legacy_account_schema_migration_keeps_dataset_and_backup(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL,
                password_hash TEXT NOT NULL, created_at DATETIME
            );
            CREATE TABLE datasets (
                id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id),
                name VARCHAR(240), filename VARCHAR(255), file_path VARCHAR(600),
                content_hash VARCHAR(64), is_demo BOOLEAN, row_count INTEGER,
                column_count INTEGER, columns JSON, created_at DATETIME
            );
            INSERT INTO users VALUES (1, 'old@example.test', 'Old user', 'hash', '2025-01-01');
            INSERT INTO datasets VALUES (7, 1, 'Kept dataset', 'kept.csv', 'storage/1/kept.csv',
                'abc', 0, 2, 1, '["value"]', '2025-01-02');
        """)

    engine = create_engine(f"sqlite:///{path}")
    backup = migrate_legacy_auth_schema(engine, Base.metadata)
    engine.dispose()

    assert backup is not None and backup.exists()
    with sqlite3.connect(backup) as old_db:
        assert old_db.execute("SELECT count(*) FROM users").fetchone()[0] == 1
        assert old_db.execute("SELECT count(*) FROM datasets").fetchone()[0] == 1
    with sqlite3.connect(path) as migrated:
        tables = {row[0] for row in migrated.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        dataset_columns = {row[1] for row in migrated.execute('PRAGMA table_info("datasets")')}
        assert "users" not in tables and "owner_id" not in dataset_columns
        row = migrated.execute("SELECT id, name, file_path FROM datasets WHERE id=7").fetchone()
        assert row == (7, "Kept dataset", "storage/1/kept.csv")
