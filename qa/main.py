from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

app = FastAPI(title="QA Demo")
items = {}


class Item(BaseModel):
    name: str = Field(min_length=1)
    price: float = Field(ge=0)


class ItemCreated(Item):
    message: str


@app.get("/")
def root():
    return {"message": "Hello, QA!"}


@app.post("/items/", status_code=201)
def create_item(item: Item) -> ItemCreated:
    if item.name in items:
        raise HTTPException(400, "Item already exists")
    items[item.name] = item
    return ItemCreated(**item.model_dump(), message=f"Item {item.name} created")


@app.get("/items/{name}")
def get_item(name: str) -> Item:
    if name not in items:
        raise HTTPException(404, "Item not found")
    return items[name]


@app.get("/items/")
def list_items() -> list[Item]:
    return list(items.values())


@app.delete("/items/{name}", status_code=204)
def delete_item(name: str):
    if items.pop(name, None) is None:
        raise HTTPException(404, "Item not found")
    return Response(status_code=204)
