import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

PATH = Path(os.environ.get("ALERT_DB","data/alerts.sqlite"))
URL = os.environ.get("MODEL_HEALTH","http://model:8080/health")

def connect():
    PATH.parent.mkdir(exist_ok=True,parents=True)
    conn=sqlite3.connect(PATH,timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, at TEXT, state TEXT)")
    return conn

def observe(conn, healthy, failures):
    previous=conn.execute("SELECT state FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    state = "healthy" if healthy else "firing"
    if (healthy or failures >= 2) and (not previous or previous[0] != state):
        stamp=datetime.now(timezone.utc).isoformat()
        with conn:
            conn.execute("INSERT INTO events(at,state) VALUES (?,?)",(stamp,state))
        print(json.dumps({"at":stamp,"dependency":"model","state":state}),flush=True)

def main():
    conn=connect()
    failures=0
    while True:
        try:
            with urlopen(URL,timeout=3) as r:
                healthy=r.status==200 and json.load(r).get("status")=="ok"
        except (OSError,ValueError):
            healthy=False
        failures=0 if healthy else failures+1
        observe(conn,healthy,failures)
        time.sleep(3)
if __name__=="__main__": main()
