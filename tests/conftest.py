import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def application(tmp_path):
    return create_app(Settings(tmp_path))


@pytest.fixture
def client(application):
    with TestClient(application, headers={"X-PolicyDesk": "1"}) as browser:
        yield browser


@pytest.fixture
def sign_in(client):
    def login(role="employee"):
        result = client.post("/api/login", json={"account": role, "password": "demo"})
        assert result.status_code == 200
        return result

    return login
