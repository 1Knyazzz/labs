import json
from contextlib import asynccontextmanager
from typing import Literal

from aiokafka import AIOKafkaProducer
from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

Topic = Literal["orders", "notifications", "errors"]


@asynccontextmanager
async def lifespan(app):
    producer = AIOKafkaProducer(bootstrap_servers="broker:9092")
    await producer.start()
    app.state.producer = producer
    try:
        yield
    finally:
        await producer.stop()


app = FastAPI(title="Kafka Producer", lifespan=lifespan)


class Event(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@app.post("/events/{topic}", status_code=202)
async def publish(topic: Topic, event: Event, request: Request):
    value = json.dumps(event.model_dump()).encode()
    metadata = await request.app.state.producer.send_and_wait(topic, value)
    return {
        "topic": metadata.topic,
        "partition": metadata.partition,
        "offset": metadata.offset,
    }
