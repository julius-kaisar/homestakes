import pytest
from fastapi.testclient import TestClient

from homestakes.db import connect, init_db
from homestakes.main import app


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "homestakes-test.db"


@pytest.fixture
def conn(db_path):
    connection = connect(db_path)
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("HOMESTAKES_DB", str(tmp_path / "web-test.db"))
    with TestClient(app) as test_client:
        yield test_client
