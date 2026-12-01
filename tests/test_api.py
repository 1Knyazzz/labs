import httpx
import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def client():
    main.users.clear()
    main.accounts.clear()
    with TestClient(main.app) as client:
        yield client


@pytest.mark.parametrize("age", [0, 25, 130])
def test_create_and_filter(client, age):
    data = {"name": "Student", "email": "student@example.com", "age": age}
    created = client.post("/users/", json=data)
    assert created.status_code == 201
    assert client.get("/users/", params={"min_age": age - 1}).json()[0]["age"] == age
    assert client.get("/users/", params={"min_age": age}).json() == []
    assert client.post("/users/", json=data).status_code == 409


def test_update_and_delete(client):
    data = {"name": "Student", "email": "student@example.com", "age": 20}
    user_id = client.post("/users/", json=data).json()["id"]
    path = f"/users/{user_id}"
    assert client.get(path).json()["name"] == "Student"
    assert client.delete(path).status_code == 401
    account = {"email": data["email"], "password": "test-only-password"}
    assert client.post("/signup", json=account).status_code == 201
    token = client.post("/login", json=account).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert (
        client.put(path, headers=headers, json={**data, "age": 21}).json()["age"] == 21
    )
    assert client.delete(path, headers=headers).status_code == 204
    assert client.delete(path, headers=headers).status_code == 404


def test_external_http_failure(client, monkeypatch):
    async def unavailable(*args, **kwargs):
        raise httpx.ConnectError("test upstream failure")

    monkeypatch.setattr(httpx.AsyncClient, "request", unavailable)
    row = client.post(
        "/users/", json={"name": "Student", "email": "student@example.com"}
    )
    assert client.get(f"/users/{row.json()['id']}/posts").status_code == 502


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_refresh_rotation_and_revocation(client):
    account = {"email": "student@example.com", "password": "test-only-password"}
    assert client.post("/signup", json=account).status_code == 201
    pair = client.post("/login", json=account).json()
    access = {"Authorization": f"Bearer {pair['access_token']}"}
    refresh_token = {"refresh_token": pair["refresh_token"]}
    assert client.get("/public-info").status_code == 200
    assert client.get("/protected").status_code == 401
    assert client.get("/protected", headers=access).json()["email"] == account["email"]
    assert client.get("/admin", headers=access).status_code == 403
    response = client.post("/refresh", json=refresh_token)
    assert response.status_code == 200
    renewed = {"refresh_token": response.json()["refresh_token"]}
    assert client.post("/refresh", json=refresh_token).status_code == 401
    assert client.post("/logout", json=renewed).status_code == 204
    assert client.post("/refresh", json=renewed).status_code == 401
    another = client.post("/login", json=account).json()["refresh_token"]
    assert client.post("/token/revoke-all", headers=access).status_code == 204
    assert client.post("/refresh", json={"refresh_token": another}).status_code == 401
