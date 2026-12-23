"""Les tests tournent sur une base à part, remplie de combats fictifs.

Avec `pytest -n 4`, chaque processus reçoit sa propre copie du même modèle : personne ne sabote le terrain d'un autre.
"""

import asyncio
import os
import subprocess

os.environ["DB_NAME"] = "_".join(filter(None, ["control_room_test", os.environ.get("PYTEST_XDIST_WORKER")]))
os.environ["INVESTIGATOR_MODEL"] = os.environ["CONTRADICTOR_MODEL"] = "test/scripted"
os.environ["LANGFUSE_PUBLIC_KEY"] = os.environ["LANGFUSE_SECRET_KEY"] = ""

import psycopg
import pytest

from rzcr import demo_data, saboteur, setup
from rzcr.config import ROOT, settings
from rzcr.db import close_pools, run

TEMPLATE = "control_room_test_modele"
DB_NAME = os.environ["DB_NAME"]


def pytest_asyncio_loop_factories(config, item):
    return {"selector": asyncio.SelectorEventLoop}  # psycopg refuse la boucle par défaut de Windows


@pytest.fixture(scope="session")
def database(testrun_uid):
    postgres = settings().dsn().rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(postgres, autocommit=True) as conn:
        conn.execute("select pg_advisory_lock(72)")  # un seul processus prépare le modèle, les autres attendent
        ready = conn.execute(
            "select shobj_description(oid, 'pg_database') from pg_database where datname = %s", [TEMPLATE]
        ).fetchone()
        if not ready or ready[0] != testrun_uid:
            conn.execute(f"drop database if exists {TEMPLATE} with (force)")
            conn.execute(f"create database {TEMPLATE}")
            _fill(TEMPLATE)
            conn.execute(f"comment on database {TEMPLATE} is '{testrun_uid}'")
        conn.execute(f"drop database if exists {DB_NAME} with (force)")
        conn.execute(f"create database {DB_NAME} template {TEMPLATE}")


def _fill(name: str) -> None:
    os.environ["DB_NAME"] = name
    settings.cache_clear()
    try:
        subprocess.run(
            "npx prisma migrate deploy", cwd=ROOT / "web", shell=True, check=True, capture_output=True, env=os.environ
        )
        demo_data.build()
        setup.prepare_arena()
        setup.grant_control()
    finally:
        os.environ["DB_NAME"] = DB_NAME
        settings.cache_clear()


@pytest.fixture
def ground(database):
    """Un terrain propre avant chaque test."""
    run(saboteur.restore())


@pytest.fixture(autouse=True)
async def _pools():
    yield
    await close_pools()
