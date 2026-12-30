from homestakes import __version__


def test_health_reports_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_root_page_loads(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Home Stakes" in response.text
    assert "Live games" in response.text
