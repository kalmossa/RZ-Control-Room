"""Connexions à PostgreSQL. Chaque métier se connecte avec son propre rôle."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any, LiteralString

import psycopg
from psycopg.rows import dict_row

from .config import ROOT, settings

Row = dict[str, Any]


@contextmanager
def connect(role: str = "owner") -> Iterator[psycopg.Connection[Row]]:
    with psycopg.connect(settings().dsn(role), row_factory=dict_row) as conn:
        yield conn


@asynccontextmanager
async def aconnect(role: str) -> AsyncIterator[psycopg.AsyncConnection[Row]]:
    async with await psycopg.AsyncConnection.connect(settings().dsn(role), row_factory=dict_row) as conn:
        yield conn


def run_sql_file(conn: psycopg.Connection[Row], name: str) -> None:
    conn.execute((ROOT / "sql" / name).read_bytes())


def rows(conn: psycopg.Connection[Row], query: LiteralString, *args: Any) -> list[Row]:
    return conn.execute(query, args).fetchall()
