"""Database configuration safeguards."""

from sqlalchemy import text

from app.db.session import engine


def test_sqlite_connections_enable_integrity_and_lock_timeout() -> None:
    if engine.dialect.name != "sqlite":
        return

    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
        assert connection.execute(text("PRAGMA busy_timeout")).scalar_one() == 5000
