"""Le fil des changements : de la boîte d'envoi PostgreSQL à Kafka, puis de Kafka à la garde.

Un changement est livré au moins une fois, jamais perdu : la boîte n'est cochée qu'après l'accusé de Kafka, et la
position de lecture n'avance qu'une fois le dossier ouvert. Un doublon ne gêne pas, un combat n'a qu'un dossier.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel

from .config import settings
from .db import aconnect


class Change(BaseModel):
    id: int
    bout_id: int
    source: str
    author: str
    at: datetime


class Bus(Protocol):
    async def send(self, changes: list[Change]) -> None: ...
    async def receive(self) -> list[Change]: ...
    async def done(self) -> None: ...


class MemoryBus:
    """Une file dans le même processus : pour les tests, et pour essayer la garde sans Kafka."""

    def __init__(self) -> None:
        self.queue: asyncio.Queue[list[Change]] = asyncio.Queue()

    async def send(self, changes: list[Change]) -> None:
        await self.queue.put(changes)

    async def receive(self) -> list[Change]:
        return await self.queue.get()

    async def done(self) -> None:
        return None


class KafkaBus:
    def __init__(self, producer: Any, consumer: Any):
        self.producer = producer
        self.consumer = consumer

    async def send(self, changes: list[Change]) -> None:
        # La clé est le combat : ses changements arrivent toujours dans l'ordre.
        await asyncio.gather(
            *[
                self.producer.send_and_wait(
                    settings().kafka_topic, c.model_dump_json().encode(), key=str(c.bout_id).encode()
                )
                for c in changes
            ]
        )

    async def receive(self) -> list[Change]:
        while True:
            batches = await self.consumer.getmany(timeout_ms=1000, max_records=100)
            if found := [Change.model_validate(json.loads(m.value)) for batch in batches.values() for m in batch]:
                return found

    async def done(self) -> None:
        await self.consumer.commit()


@asynccontextmanager
async def kafka() -> AsyncIterator[KafkaBus]:
    from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
    from aiokafka.admin import AIOKafkaAdminClient, NewTopic
    from aiokafka.errors import TopicAlreadyExistsError

    logging.getLogger("aiokafka").setLevel(logging.WARNING)
    s = settings()
    admin = AIOKafkaAdminClient(bootstrap_servers=s.kafka_url)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(s.kafka_topic, num_partitions=3, replication_factor=1)])
    except TopicAlreadyExistsError:
        pass
    finally:
        await admin.close()
    producer = AIOKafkaProducer(bootstrap_servers=s.kafka_url, acks="all", enable_idempotence=True)
    consumer = AIOKafkaConsumer(
        s.kafka_topic,
        bootstrap_servers=s.kafka_url,
        group_id="rzcr-garde",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await producer.start()
    try:
        await consumer.start()
        try:
            yield KafkaBus(producer, consumer)
        finally:
            await consumer.stop()
    finally:
        await producer.stop()


async def relay_once(bus: Bus) -> int:
    """Envoie ce qui attend dans la boîte. Les lignes restent verrouillées jusqu'à l'accusé de réception."""
    async with aconnect("engine") as conn:
        waiting = await (
            await conn.execute(
                """select id, bout_id, source, author, at from arena.changes where sent_at is null
                   order by id limit 200 for update skip locked"""
            )
        ).fetchall()
        if waiting:
            await bus.send([Change.model_validate(w) for w in waiting])
            await conn.execute(
                "update arena.changes set sent_at = now() where id = any(%s)", [[w["id"] for w in waiting]]
            )
        await conn.commit()
    return len(waiting)
