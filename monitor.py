"""Poll llama.cpp and persist only health transitions."""
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

PATH = Path(os.environ.get("ALERT_DB", "data/alerts.sqlite"))
URL = os.environ.get("MODEL_HEALTH", "http://model:8080/health")


def connect():
    PATH.parent.mkdir(exist_ok=True, parents=True)
    conn = sqlite3.connect(PATH, timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, at TEXT, state TEXT)")
    return conn


def probe():
    try:
        with urlopen(URL, timeout=3) as response:
            payload = json.loads(response.read(65537))
            return response.status == 200 and isinstance(payload, dict) and payload.get("status") == "ok"
    except (OSError, ValueError, RecursionError, HTTPException):
        return False


def poll(conn, failures):
    healthy = probe()
    failures = 0 if healthy else failures + 1
    if failures == 1:
        return failures
    previous = conn.execute("SELECT state FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    state = "healthy" if healthy else "firing"
    if not previous or previous[0] != state:
        stamp = datetime.now(timezone.utc).isoformat()
        with conn:
            conn.execute("INSERT INTO events(at,state) VALUES (?,?)", (stamp, state))
        print(json.dumps({"at": stamp, "dependency": "model", "state": state}), flush=True)
    return failures


def main():
    conn = connect()
    failures = 0
    while True:
        failures = poll(conn, failures)
        time.sleep(3)


if __name__ == "__main__":
    main()
