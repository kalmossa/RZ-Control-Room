"""La garde en direct : un résultat change dans la base, un dossier s'ouvre dans la seconde.

`watch` relit toute la base. La garde, elle, ne regarde que ce qui vient de bouger.
"""

import asyncio
import random
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import psycopg

from . import engine, saboteur
from .bus import Bus, relay_once
from .config import settings
from .db import aconnect

# Ce que le correcteur écrit a déjà été validé par une personne, et `owner` ne fait que remettre la copie à neuf.
TRUSTED = {"corrector", "owner"}


async def on_duty() -> UUID | None:
    """Le passage de la garde en cours, ou None. Le verrou tombe tout seul si le programme s'arrête net."""
    async with aconnect("engine") as conn:
        row = await (
            await conn.execute(
                """select r.id from control.runs r where r.kind = 'guard' and r.status = 'running'
                     and exists (select from pg_locks l join pg_database d on d.oid = l.database
                                 where l.locktype = 'advisory' and l.objid = %s and d.datname = current_database())
                   order by r.started_at desc limit 1""",
                [engine.GROUND_LOCK],
            )
        ).fetchone()
    return row["id"] if row else None


@asynccontextmanager
async def _shift(say: engine.Progress) -> AsyncIterator[UUID]:
    """Remet la copie à neuf, réserve le terrain, et ouvre un passage de garde."""
    await engine.clear_ground()
    lock = await psycopg.AsyncConnection.connect(settings().dsn("engine"), autocommit=True)
    try:
        got = await (await lock.execute("select pg_try_advisory_lock(%s)", [engine.GROUND_LOCK])).fetchone()
        if not got or not got[0]:
            raise engine.GroundTaken("une garde tourne déjà")
        game = uuid4()
        async with aconnect("engine") as conn:
            # Les changements d'avant la prise de poste ont été effacés avec le reste du terrain.
            await conn.execute("update arena.changes set sent_at = now() where sent_at is null")
            await conn.execute("update control.runs set status = 'failed' where kind = 'guard' and status = 'running'")
            await conn.execute(
                "insert into control.games (id, seed, round, plan, perimeter) values (%s, 0, 1, '{}', '{}')", [game]
            )
            await conn.commit()
        run_id = await engine.start_run("guard", game)
        say("La garde a pris son poste.")
        yield run_id
    finally:
        await lock.close()


async def stand(rt: engine.Runtime, bus: Bus, say: engine.Progress = lambda _: None) -> None:
    """Monte la garde jusqu'à l'arrêt du programme."""
    opened = 0
    began = datetime.now(UTC)
    async with _shift(say) as run_id:

        async def relay() -> None:
            while True:
                if not await relay_once(bus):
                    await asyncio.sleep(0.3)

        seats = asyncio.Semaphore(settings().llm_concurrency)

        async def inquire(bout_id: int, case: engine.Case) -> None:
            async with seats:
                await engine.follow(rt, run_id, "watch", *case)
            say(f"Combat {bout_id} : enquête terminée.")

        async def look() -> None:
            nonlocal opened
            while True:
                changes = [c for c in await bus.receive() if c.author not in TRUSTED and c.at >= began]
                for bout_id in dict.fromkeys(c.bout_id for c in changes):
                    case = await engine.open_case(run_id, bout_id)
                    if case is None:
                        continue
                    opened += 1
                    first = min(c.at for c in changes if c.bout_id == bout_id)
                    say(f"Combat {bout_id} : dossier ouvert {(datetime.now(UTC) - first).total_seconds():.1f} s après.")
                    group.create_task(inquire(bout_id, case))  # l'attaque suivante n'attend pas la fin de l'enquête
                await bus.done()

        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(relay())
                group.create_task(look())
        finally:
            await asyncio.shield(engine.finish_run(run_id, {"opened": opened}))


async def strike(kind: str | None = None, patience: float = 20) -> dict[str, Any]:
    """Un seul coup du saboteur pendant la garde, puis le temps qu'elle met à le voir."""
    run_id = await on_duty()
    if run_id is None:
        raise engine.GroundTaken("aucune garde en cours. Lance « uv run rzcr guard » dans un autre terminal")
    rng = random.SystemRandom()
    chosen = kind or rng.choice([*saboteur.SABOTAGES])
    async with aconnect("engine") as conn:
        row = await (await conn.execute("select game_id from control.runs where id = %s", [run_id])).fetchone()
        assert row is not None  # noqa: S101
        used = await (
            await conn.execute(
                """select b.fighter1_id, b.fighter2_id from secret.items i join arena.bouts b on b.id = i.bout_id
                   where i.run_id = %s""",
                [row["game_id"]],
            )
        ).fetchall()
    async with aconnect("saboteur") as conn:
        hand = saboteur.Saboteur(conn, row["game_id"], rng.randrange(1_000_000))
        hand.used_fighters = {f for u in used for f in u.values()}
        plan = {chosen: 1}
        is_trap = chosen in saboteur.TRAPS
        item = (await hand.play({} if is_trap else plan, plan if is_trap else {}, 0))[0]
    began = time.monotonic()
    while time.monotonic() - began < patience:
        async with aconnect("engine") as conn:
            case = await (
                await conn.execute(
                    "select id from control.cases where run_id = %s and bout_id = %s", [run_id, item.bout_id]
                )
            ).fetchone()
        if case:
            return {"kind": chosen, "bout_id": item.bout_id, "seen_after": time.monotonic() - began}
        await asyncio.sleep(0.05)
    return {"kind": chosen, "bout_id": item.bout_id, "seen_after": None}
