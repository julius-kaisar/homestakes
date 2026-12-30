import pytest

from homestakes.db import connect, init_db


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "homestakes-test.db"


@pytest.fixture
def conn(db_path):
    connection = connect(db_path)
    init_db(connection)
    yield connection
    connection.close()
