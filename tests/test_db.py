import sqlite3

import pytest

from homestakes.db import connect, init_db, resolve_db_path, utcnow


def test_init_db_is_idempotent(conn):
    init_db(conn)
    tables = {
        row["name"]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }

    assert {"player", "game", "game_player", "txn"} <= tables


def test_foreign_keys_are_enabled(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_foreign_key_constraints_are_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO game_player (game_id, player_id) VALUES (999, 999)")


def test_file_database_uses_wal_and_creates_parent(tmp_path):
    path = tmp_path / "nested" / "poker.db"
    connection = connect(path)
    try:
        mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        connection.close()

    assert path.exists()
    assert mode.lower() == "wal"


def test_environment_variable_selects_database_path(monkeypatch, tmp_path):
    configured = tmp_path / "from-env.db"
    monkeypatch.setenv("HOMESTAKES_DB", str(configured))
    monkeypatch.chdir(tmp_path)

    assert resolve_db_path() == str(configured)

    connection = connect()
    connection.close()
    assert configured.exists()


def test_utcnow_is_iso_8601_utc():
    stamp = utcnow()

    assert stamp.endswith("Z")
    assert "T" in stamp
