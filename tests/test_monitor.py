import io
from contextlib import closing
from unittest.mock import Mock

from fastapi.testclient import TestClient
from app import app
import monitor


def test_alert_history(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "PATH", tmp_path / "alerts.sqlite")
    ok = b'{"status":"ok"}'
    replies = [ok, b'[]', ok, TimeoutError(), b'null', b'bad', ok]
    responses = []
    for body in replies:
        if isinstance(body, Exception):
            responses.append(body)
        else:
            response = io.BytesIO(body)
            response.status = 200
            responses.append(response)
    monkeypatch.setattr(monitor, "urlopen", Mock(side_effect=responses))
    client = TestClient(app)
    with closing(monitor.connect()) as conn:
        failures = 0
        for expected in [1, 1, 1, 1, 2, 2, 3]:
            failures = monitor.poll(conn, failures)
            events = client.get("/api/alerts").json()
            assert len(events) == expected
        assert [e["state"] for e in events] == ["healthy", "firing", "healthy"]
