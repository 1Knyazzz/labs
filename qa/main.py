from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

app = FastAPI(title="QA Demo")
items = {}


class Item(BaseModel):
    name: str = Field(min_length=1)
    price: float = Field(ge=0)


@app.post("/items/", status_code=201)
def create_item(item: Item):
    items[item.name] = item
    return item


@app.delete("/items/{name}", status_code=204)
def delete_item(name: str):
    if items.pop(name, None) is None:
        raise HTTPException(404, "Item not found")
    return Response(status_code=204)
