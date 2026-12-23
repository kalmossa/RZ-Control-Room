import asyncio
import os
from contextlib import asynccontextmanager

import pytest

from rzcr import bus, engine, guard
from rzcr.db import connect, rows

from scripted import Scripted  # isort: skip

pytestmark = pytest.mark.usefixtures("ground")


@asynccontextmanager
async def on_guard(wire, brain=None):
    ready = asyncio.Event()
    async with engine.runtime(brain or Scripted()) as rt:
        task = asyncio.create_task(guard.stand(rt, wire, lambda _: ready.set()))
        try:
            await asyncio.wait_for(ready.wait(), 20)
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def test_the_guard_sees_an_attack_and_keeps_the_ground_for_itself():
    async with on_guard(bus.MemoryBus()):
        assert await guard.on_duty()
        for kind in ("carte", "fiche", "faux_signalement"):
            assert (await guard.strike(kind))["seen_after"] is not None
        with pytest.raises(engine.GroundTaken):
            await engine.clear_ground()
    assert await guard.on_duty() is None
    await engine.clear_ground()


async def test_a_slow_inquiry_never_delays_the_next_alarm():
    class Slow(Scripted):
        async def __call__(self, model, messages, tools):
            await asyncio.sleep(60)

    async with on_guard(bus.MemoryBus(), Slow()):
        for _ in range(2):  # sans preuve extérieure : les règles hésitent, les agents sont appelés
            assert (await guard.strike("majorite_temoin", patience=10))["seen_after"] is not None


async def test_a_change_waits_when_nobody_carries_it():
    class Broken(bus.MemoryBus):
        async def send(self, changes):
            raise ConnectionError("Kafka est éteint")

    with connect("saboteur") as conn:
        conn.execute("insert into arena.reports (bout_id, author, body) values (1, 'visiteur', 'faux')")
    with pytest.raises(ConnectionError):
        await bus.relay_once(Broken())
    wire = bus.MemoryBus()
    assert await bus.relay_once(wire) >= 1
    assert [c for c in await wire.receive() if c.source == "report" and c.author == "saboteur"]
    assert await bus.relay_once(wire) == 0


def test_nobody_can_wipe_their_tracks():
    for role in ("saboteur", "corrector", "agent_ro"):
        with connect(role) as conn, pytest.raises(Exception, match=r"permission denied|read-only"):
            conn.execute("delete from arena.changes")
    with connect("saboteur") as conn:
        conn.execute("update arena.bouts set winner_id = fighter1_id where id = (select min(id) from arena.bouts where winner_id = fighter2_id)")  # fmt: skip  # noqa: E501
        conn.rollback()
    with connect() as conn:  # annulé, donc jamais annoncé
        assert not rows(conn, "select 1 from arena.changes where source = 'card' and author = 'saboteur' and sent_at is null")  # fmt: skip  # noqa: E501


@pytest.mark.skipif(not os.environ.get("KAFKA_TEST"), reason="demande un Kafka : KAFKA_TEST=1")
async def test_the_same_through_a_real_kafka():
    async with bus.kafka() as wire, on_guard(wire):
        assert (await guard.strike("carte"))["seen_after"] is not None
