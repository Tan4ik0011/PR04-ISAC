from contextlib import closing
import sqlite3

import pytest
import engine


def test_upgrade_preserves_old_writer(tmp_path, monkeypatch):
    path = tmp_path / "jobs.sqlite"
    monkeypatch.setattr(engine, "DB", path)
    with closing(sqlite3.connect(path)) as old, old:
        old.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, profile TEXT, status TEXT, attempts INTEGER, elapsed REAL)")
        old.execute("INSERT INTO jobs VALUES ('a','decision','validated',1,1.3)")
    for _ in range(2):
        with closing(engine.db()) as con:
            assert con.execute("PRAGMA user_version").fetchone() == (1,)
            assert con.execute("SELECT id,elapsed FROM jobs").fetchall() == [("a", 1.3)]
            assert "jobs_status_elapsed" in [r[1] for r in con.execute("PRAGMA index_list(jobs)")]
    with closing(sqlite3.connect(path)) as old, old:
        old.execute("INSERT INTO jobs VALUES ('b','decision','unavailable',1,0)")
    with closing(engine.db()) as con:
        assert con.execute("SELECT count(*) FROM jobs").fetchone() == (2,)


def test_refuse_newer_database(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "DB", tmp_path / "jobs.sqlite")
    with closing(sqlite3.connect(engine.DB)) as con:
        con.execute("PRAGMA user_version=2")
    with pytest.raises(RuntimeError, match="schema"):
        engine.db()
    with closing(sqlite3.connect(engine.DB)) as con:
        assert con.execute("PRAGMA user_version").fetchone() == (2,)


def test_incompatible_v0_rolls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "DB", tmp_path / "jobs.sqlite")
    with closing(sqlite3.connect(engine.DB)) as con:
        con.execute("CREATE TABLE jobs(id TEXT)")
    with pytest.raises(RuntimeError, match="columns"):
        engine.db()
    with closing(sqlite3.connect(engine.DB)) as con:
        assert con.execute("PRAGMA user_version").fetchone() == (0,)

def test_upgrade_status_only_v1_index(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "DB", tmp_path / "jobs.sqlite")
    with closing(sqlite3.connect(engine.DB)) as con, con:
        con.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, profile TEXT, status TEXT, attempts INTEGER, elapsed REAL)")
        con.execute("CREATE INDEX jobs_status ON jobs(status)")
        con.execute("PRAGMA user_version=1")
        con.execute("INSERT INTO jobs VALUES ('old','decision','validated',1,5.0)")
    with closing(engine.db()) as con:
        assert con.execute("SELECT id FROM jobs").fetchall() == [("old",)]
        names = {row[1] for row in con.execute("PRAGMA index_list(jobs)")}
        assert "jobs_status_elapsed" in names
        assert "jobs_status" not in names
