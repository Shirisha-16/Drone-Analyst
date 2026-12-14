from fastapi.testclient import TestClient

from analyst.server import app

client = TestClient(app)


def test_health() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_dashboard_serves() -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Northline" in r.text


def test_report_page() -> None:
    r = client.get("/report")
    assert r.status_code == 200
    assert "SQLite" in r.text


def test_ask_endpoint() -> None:
    r = client.post("/api/ask", json={"question": "show all truck events"})
    assert r.status_code == 200
    assert "12:00" in r.json()["answer"]
