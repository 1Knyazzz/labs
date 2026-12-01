import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from aiokafka import AIOKafkaConsumer
from fastapi import FastAPI

log = logging.getLogger("uvicorn.error")


async def process(record):
    await asyncio.sleep(1)
    log.info(
        "processed topic=%s partition=%s offset=%s",
        record.topic,
        record.partition,
        record.offset,
    )


async def consume(consumer):
    while True:
        batch = await consumer.getmany(timeout_ms=1000, max_records=16)
        tasks = [
            asyncio.create_task(process(record))
            for records in batch.values()
            for record in records
        ]
        if tasks:
            await asyncio.gather(*tasks)
            await consumer.commit()


@asynccontextmanager
async def lifespan(app):
    consumer = AIOKafkaConsumer(
        "orders",
        "notifications",
        "errors",
        bootstrap_servers="broker:9092",
        group_id="training-consumer",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    await consumer.start()
    task = asyncio.create_task(consume(consumer))
    app.state.consumer_task = task
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        await consumer.stop()


app = FastAPI(title="Kafka Consumer", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"running": not app.state.consumer_task.done()}
