import json
import engine
from fastapi.testclient import TestClient
from app import app

def test_attempt_and_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(engine,"DB",tmp_path/"trace.db")
    replies = iter(["{}",json.dumps({"values":[2,4,8],"coverage":0.75})])
    result = engine.generate("median_coverage","report",lambda _:next(replies))
    assert [a["state"] for a in result["attempts"]] == ["invalid","validated"]
    assert "0.75" in result["pytest"]
    assert TestClient(app).get("/api/metrics").json()[0]["count"] == 1

def test_outage(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,"DB",tmp_path/"trace.db")
    def unavailable(_): raise TimeoutError
    assert engine.generate("decision","test",unavailable)["status"]=="unavailable"

def test_disallowed_output(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,"DB",tmp_path/"trace.db")
    result=engine.generate("decision","ticket",lambda _: '{"edit_file":"Backend/app.py"}')
    assert result["pytest"] is None and len(result["attempts"])==3

def test_invalid_profile():
    assert TestClient(app).post("/api/tests",json={"profile":"unknown","text":"x"}).status_code==422
def test_upgrade_preserves_existing_job(tmp_path,monkeypatch):
    import sqlite3
    path = tmp_path / "jobs.sqlite"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, profile TEXT, status TEXT, attempts INTEGER, elapsed REAL)")
        con.execute("INSERT INTO jobs VALUES ('old','decision','validated',1,5.0)")
    monkeypatch.setattr(engine,"DB",path)
    con = engine.db()
    try:
        assert con.execute("SELECT id FROM jobs").fetchall() == [("old",)]
        assert con.execute("PRAGMA user_version").fetchone() == (1,)
    finally:
        con.close()

def test_full_capacity_returns_429(monkeypatch):
    from threading import BoundedSemaphore
    import app as module
    slots=BoundedSemaphore(1)
    slots.acquire()
    monkeypatch.setattr(module,"slots",slots)
    response=TestClient(app).post("/api/tests",json={"profile":"decision","text":"boundary"})
    assert response.status_code==429
    assert response.headers["retry-after"]=="5"
