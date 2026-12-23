"""Les tests tournent sur une base à part, remplie de combats fictifs."""

import asyncio
import os
import subprocess

os.environ["DB_NAME"] = "control_room_test"
os.environ["INVESTIGATOR_MODEL"] = os.environ["CONTRADICTOR_MODEL"] = "test/scripted"
os.environ["LANGFUSE_PUBLIC_KEY"] = os.environ["LANGFUSE_SECRET_KEY"] = ""

import psycopg
import pytest

from rzcr import demo_data, saboteur, setup
from rzcr.config import ROOT, settings
from rzcr.db import close_pools, run


def pytest_asyncio_loop_factories(config, item):
    return {"selector": asyncio.SelectorEventLoop}  # psycopg refuse la boucle par défaut de Windows


@pytest.fixture(scope="session")
def database():
    dsn = settings().dsn()
    with psycopg.connect(dsn.rsplit("/", 1)[0] + "/postgres", autocommit=True) as conn:
        conn.execute("drop database if exists control_room_test with (force)")
        conn.execute("create database control_room_test")
    subprocess.run(
        "npx prisma migrate deploy", cwd=ROOT / "web", shell=True, check=True, capture_output=True, env=os.environ
    )
    demo_data.build()
    setup.prepare_arena()
    setup.grant_control()


@pytest.fixture
def ground(database):
    """Un terrain propre avant chaque test."""
    run(saboteur.restore())


@pytest.fixture(autouse=True)
async def _pools():
    yield
    await close_pools()
