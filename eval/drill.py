"""Rehearse a local API rollback on a single loopback port, without real weights."""
import io
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen, Request

ROOT = Path(__file__).resolve().parents[1]
TAG = "v1.0.0-course"
FILES = ["app.py", "propose.py", "engine.py", "Backend/benchmark_stats.py", "static"]
BASE = "http://127.0.0.1:18097"


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        value = self.server.status
        self.send_response(value)
        self.end_headers()
        self.wfile.write(b'{"status":"ok"}' if value == 200 else b'{}')

    def do_POST(self):
        self.send_response(503)
        self.end_headers()


def fetch(path, body=None):
    req = Request(BASE + path, data=json.dumps(body).encode() if body else None,
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=2) as reply:
            return reply.status, json.load(reply)
    except HTTPError as error:
        return error.code, json.load(error)


@contextmanager
def process(folder, env, *args):
    child = subprocess.Popen([sys.executable, *args], cwd=folder, env=env,
                             stdout=subprocess.DEVNULL)
    try:
        yield child
    finally:
        child.terminate()
        child.wait(timeout=10)


def wait_for(child, path, ready):
    deadline = time.monotonic() + 16
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError("Child exited during drill")
        try:
            status, data = fetch(path)
            if status == 200 and ready(data):
                return data
        except OSError:
            pass
        time.sleep(.2)
    raise RuntimeError("Timeout waiting for " + path)


def check(condition, details):
    if not condition:
        raise RuntimeError(details)


def run(folder, fixture):
    old = folder / "release"
    archive = subprocess.check_output(["git", "archive", "--format=zip", TAG, *FILES], cwd=ROOT)
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        files.extractall(old)
    current = folder / "candidate"
    for name in FILES + ["monitor.py", "migrations"]:
        if (ROOT / name).is_dir():
            shutil.copytree(ROOT / name, current / name)
        else:
            (current / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, current / name)
    endpoint = "http://127.0.0.1:" + str(fixture.server_port)
    env = dict(os.environ, PR04_DB=str(folder / "jobs.sqlite"), ALERT_DB=str(folder / "alerts.sqlite"),
               MODEL_HEALTH=endpoint + "/health", QWEN_URL=endpoint + "/v1/chat/completions",
               NO_PROXY="127.0.0.1")
    report = {"scope": "local uvicorn, simulated model HTTP, shared temporary SQLite", "steps": []}
    for i, version in enumerate([current, old, current]):
        with process(version, env, "-m", "uvicorn", "app:app", "--port", "18097",
                     "--log-level", "warning") as web:
            wait_for(web, "/health", lambda d: d == {"ok": True})
            if i == 0:
                with process(current, env, "monitor.py") as monitor:
                    for code, state in [(200, "healthy"), (503, "firing"), (200, "healthy")]:
                        fixture.status = code
                        events = wait_for(monitor, "/api/alerts", lambda d: d and d[0]["state"] == state)
                        if code == 503:
                            status, data = fetch("/api/tests", {"profile": "decision", "text": "drill"})
                            check(status == 503 and data["status"] == "unavailable", data)
                            report["generation_http"] = status
                    check([e["state"] for e in events] == ["healthy", "firing", "healthy"], events)
                    report["events_oldest_first"] = events[::-1]
            status, history = fetch("/api/alerts")
            check(status == (404 if i == 1 else 200), status)
            if i != 1:
                check(history == events, history)
            metrics_status, metrics = fetch("/api/metrics")
            check(metrics_status == 200 and len(metrics) == 1 and metrics[0]["status"] == "unavailable"
                  and metrics[0]["count"] == 1, metrics)
            report["steps"].append(dict(version=TAG if i == 1 else "candidate", health=200,
                                        alerts_http=status, unavailable_jobs=1))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    with TemporaryDirectory() as temp, HTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.status = 200
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(Path(temp), server)
        finally:
            server.shutdown()
