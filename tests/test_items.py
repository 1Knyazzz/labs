import pytest
from fastapi.testclient import TestClient

from qa.main import app, items


@pytest.fixture
def client():
    items.clear()
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(("name", "price"), [("book", 10.5), ("pen", 0), ("bag", 25)])
def test_create_item(client, name, price):
    response = client.post("/items/", json={"name": name, "price": price})
    assert response.status_code == 201
    assert response.json() == {"name": name, "price": price}


def test_delete_item(client):
    client.post("/items/", json={"name": "book", "price": 7})
    assert client.delete("/items/book").status_code == 204
    assert client.delete("/items/book").status_code == 404


def test_delete_unknown_item(client):
    assert client.delete("/items/missing").status_code == 404
