from contextlib import asynccontextmanager

import httpx
import pytest

from rzcr import engine
from rzcr.api import Desk, app
from rzcr.config import settings
from rzcr.db import connect, rows

from scripted import Scripted  # isort: skip

pytestmark = pytest.mark.usefixtures("ground")


@asynccontextmanager
async def office():
    async with engine.runtime(Scripted()) as rt:
        app.state.desk = Desk(rt)
        transport = httpx.ASGITransport(app=app)
        headers = {"Authorization": f"Bearer {settings().api_key}"}
        async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as c:
            yield c


async def test_nothing_works_without_the_key():
    async with office() as client:
        bad = {"Authorization": "Bearer non"}
        assert (await client.get("/activity", headers=bad)).status_code == 401
        assert (await client.post("/work", json={"kind": "watch"}, headers=bad)).status_code == 401
        assert (await client.post("/cases/x/decision", json={}, headers=bad)).status_code == 401


async def test_a_game_then_a_decision():
    async with office() as client:
        assert (await client.post("/work", json={"kind": "bench", "seed": 5})).status_code == 202
        assert (await client.post("/work", json={"kind": "bench"})).status_code == 409
        await app.state.desk.task
        with connect() as conn:
            case = rows(conn, """select c.id, c.bout_id, c.final from control.cases c
                                 where c.status = 'awaiting' and c.final <> 'undetermined' limit 1""")[0]  # fmt: skip
        shown = await client.get(f"/cases/{case['bout_id']}/preview", params={"result": case["final"]})
        assert shown.status_code == 200 and shown.json()
        url = f"/cases/{case['id']}/decision"
        assert (await client.post(url, json={"verdict": "approve", "reason": "", "decided_by": "x"})).status_code == 422
        order = {"verdict": "approve", "reason": "les bilans concordent", "decided_by": "test"}
        assert (await client.post(url, json=order)).json() == {"status": "approved"}
        assert (await client.post(url, json=order)).status_code == 409
        assert (await client.get("/journal")).json()["broken_at"] is None


async def test_the_map_of_the_game_agrees_with_the_score():
    async with office() as client:
        await client.post("/work", json={"kind": "bench", "seed": 6})
        await app.state.desk.task
        with connect() as conn:
            run = rows(conn, "select id, metrics from control.runs order by started_at desc limit 1")[0]
        cells = (await client.get(f"/runs/{run['id']}/terrain")).json()
        assert (await client.get("/runs/00000000-0000-0000-0000-000000000000/terrain")).status_code == 404
    assert len(cells) == 200
    for name in ("majority", "expert", "reader", "investigator", "duo", "cascade"):
        fates = [c["fate"].get(name) for c in cells]
        wanted = run["metrics"][name]
        assert fates.count("fixed") == wanted["fixed"] and fates.count("fooled") == wanted["fooled"]
        assert fates.count("false_alarm") == wanted["false_alarms"] and fates.count("doubt") == wanted["doubts"]
    with connect() as conn:  # un dossier encore à décider ne révèle pas sa réponse
        waiting = {str(r["id"]) for r in rows(conn, "select id from control.cases where status = 'awaiting'")}
    assert waiting and not waiting & {c["case_id"] for c in cells}
