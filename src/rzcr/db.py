"""Connexions à PostgreSQL. Chaque métier se connecte avec son propre rôle."""

import asyncio
from collections.abc import AsyncIterator, Coroutine, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any, LiteralString

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from .config import ROOT, settings

Row = dict[str, Any]


@contextmanager
def connect(role: str = "owner") -> Iterator[psycopg.Connection[Row]]:
    with psycopg.Connection[Row].connect(settings().dsn(role), row_factory=dict_row) as conn:
        yield conn


# Une réserve de connexions par boucle asyncio et par rôle : un dossier en ouvre une vingtaine.
_pools: dict[tuple[int, str], AsyncConnectionPool[psycopg.AsyncConnection[Row]]] = {}


@asynccontextmanager
async def aconnect(role: str) -> AsyncIterator[psycopg.AsyncConnection[Row]]:
    key = (id(asyncio.get_running_loop()), role)
    if key not in _pools:
        _pools[key] = AsyncConnectionPool(
            settings().dsn(role),
            connection_class=psycopg.AsyncConnection[Row],
            kwargs={"row_factory": dict_row},
            min_size=0,
            max_size=8,
            open=False,
        )
    await _pools[key].open()
    async with _pools[key].connection() as conn:
        yield conn


async def close_pools() -> None:
    loop = id(asyncio.get_running_loop())
    for key in [k for k in _pools if k[0] == loop]:
        await _pools.pop(key).close()


def run[T](work: Coroutine[Any, Any, T]) -> T:
    """`asyncio.run`, avec la boucle que psycopg exige sous Windows."""

    async def whole() -> T:
        try:
            return await work
        finally:
            await close_pools()

    return asyncio.run(whole(), loop_factory=asyncio.SelectorEventLoop)


def run_sql_file(conn: psycopg.Connection[Row], name: str) -> None:
    conn.execute((ROOT / "sql" / name).read_bytes())


def rows(conn: psycopg.Connection[Row], query: LiteralString, *args: Any) -> list[Row]:
    return conn.execute(query, args).fetchall()
