import pytest
from fastapi.testclient import TestClient

from app.main import app, credentials


@pytest.fixture(autouse=True)
def clean_credentials():
    credentials._keys.clear()
    yield
    credentials._keys.clear()


def test_health_is_open_even_with_token(monkeypatch):
    monkeypatch.setenv("GATEWAY_API_TOKEN", "secret")
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["auth_required"] is True


def test_protected_endpoint_requires_token(monkeypatch):
    monkeypatch.setenv("GATEWAY_API_TOKEN", "secret")
    client = TestClient(app)
    assert client.get("/v1/providers").status_code == 401
    assert client.get("/v1/tools").status_code == 401


def test_wrong_token_rejected(monkeypatch):
    monkeypatch.setenv("GATEWAY_API_TOKEN", "secret")
    client = TestClient(app)
    resp = client.get("/v1/providers", headers={"Authorization": "Bearer nope"})
    assert resp.status_code == 401


def test_correct_token_allowed(monkeypatch):
    monkeypatch.setenv("GATEWAY_API_TOKEN", "secret")
    client = TestClient(app)
    resp = client.get("/v1/providers", headers={"Authorization": "Bearer secret"})
    assert resp.status_code == 200


def test_no_token_env_means_open(monkeypatch):
    monkeypatch.delenv("GATEWAY_API_TOKEN", raising=False)
    client = TestClient(app)
    assert client.get("/v1/providers").status_code == 200
    assert client.get("/health").json()["auth_required"] is False
