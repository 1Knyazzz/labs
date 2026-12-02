import pytest
from fastapi.testclient import TestClient

from qa.main import app, items


@pytest.fixture
def client():
    items.clear()
    with TestClient(app) as client:
        yield client


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello, QA!"}


@pytest.mark.parametrize(("name", "price"), [("book", 10.5), ("pen", 0), ("bag", 25)])
def test_create_item(client, name, price):
    response = client.post("/items/", json={"name": name, "price": price})
    assert response.status_code == 201
    assert response.json() == {
        "name": name,
        "price": price,
        "message": f"Item {name} created",
    }


def test_create_duplicate_item(client):
    client.post("/items/", json={"name": "book", "price": 7})
    response = client.post("/items/", json={"name": "book", "price": 9})
    assert response.status_code == 400
    assert response.json() == {"detail": "Item already exists"}
    assert client.get("/items/book").json()["price"] == 7


def test_get_item(client):
    data = {"name": "book", "price": 7}
    client.post("/items/", json=data)
    response = client.get("/items/book")
    assert response.status_code == 200
    assert response.json() == data


def test_get_missing_item(client):
    response = client.get("/items/missing")
    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}


def test_list_items(client):
    assert client.get("/items/").json() == []
    data = {"name": "book", "price": 7}
    client.post("/items/", json=data)
    response = client.get("/items/")
    assert response.status_code == 200
    assert response.json() == [data]


def test_delete_item(client):
    client.post("/items/", json={"name": "book", "price": 7})
    assert client.delete("/items/book").status_code == 204
    assert client.delete("/items/book").status_code == 404


def test_delete_unknown_item(client):
    assert client.delete("/items/missing").status_code == 404
