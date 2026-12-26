import pytest
from fastapi.testclient import TestClient
import app


@pytest.mark.parametrize("text", ["", "  ", "x" * 4001])
def test_bad_text_stops_before_generation(monkeypatch, text):
    monkeypatch.setattr(app, "generate", lambda *_: pytest.fail("unexpected generation"))
    response = TestClient(app.app).post("/api/tests", json={"profile": "decision", "text": text})
    assert response.status_code == 422


@pytest.mark.parametrize("status,http", [("unavailable", 503), ("rejected", 422)])
def test_failure_never_offers_code(monkeypatch, status, http):
    monkeypatch.setattr(app, "generate", lambda *_: {"status": status, "pytest": None})
    response = TestClient(app.app).post("/api/tests", json={"profile": "decision", "text": "x" * 4000})
    assert response.status_code == http
    assert response.json()["pytest"] is None
