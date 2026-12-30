from fastapi.testclient import TestClient

from homestakes.main import app

client = TestClient(app)


def test_health_reports_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_root_page_loads():
    response = client.get("/")

    assert response.status_code == 200
    assert "Home Stakes" in response.text
