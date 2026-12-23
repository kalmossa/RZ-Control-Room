"""Le système entier, sur une vraie base PostgreSQL et de vrais outils MCP. Seul le modèle est joué."""

import psycopg
import pytest
from langgraph.types import Command
from mcp import Client

from rzcr import agents, corrector, dossier, engine, memory, rules, scoring
from rzcr.config import settings
from rzcr.db import aconnect, connect, rows
from rzcr.mcp_server import server
from scripted import Obedient, Scripted

pytestmark = pytest.mark.usefixtures("ground")


async def play(brain, seed=3, **options):
    async with engine.runtime(brain) as rt:
        run_id, metrics = await engine.bench(rt, seed, ordinary=15, **options)
    with connect() as conn:
        cases = rows(conn, "select * from control.cases where run_id = %s order by created_at", run_id)
        key = {r["bout_id"]: r for r in rows(
            conn, "select i.* from secret.items i join control.runs r on r.game_id = i.run_id where r.id = %s", run_id
        )}  # fmt: skip
    return cases, key, metrics


async def resume(case_id, **ruling):
    # Un nouveau moteur à chaque fois : la pause doit survivre à un redémarrage.
    async with engine.runtime(Scripted()) as rt:
        return await rt.flow.ainvoke(
            Command(resume={"reason": "vérifié", "decided_by": "test", **ruling}),
            {"configurable": {"thread_id": str(case_id)}},
        )


def differences():
    with connect() as conn:
        return sum(
            rows(conn, query)[0]["n"]
            for query in (
                "select count(*) n from arena.bouts a join rz.bouts r using (id) where a.* is distinct from r.*",
                "select count(*) n from arena.history a join rz.history r using (id) where a.* is distinct from r.*",
                "select count(*) n from arena.fighters a join rz.fighters r using (id) where a.* is distinct from r.*",
            )
        )


# --- droits ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "query"),
    [
        ("agent_ro", "select * from secret.items"),
        ("agent_ro", "select * from rz.bouts limit 1"),
        ("agent_ro", "select * from control.cases"),
        ("agent_ro", "delete from memory.lessons"),
        ("agent_ro", "update arena.bouts set winner_id = null"),
        ("agent_ro", "set transaction read write; delete from arena.reports"),
        ("corrector", "select * from secret.items"),
        ("corrector", "update arena.bouts set fighter1_id = 1"),
        ("corrector", "update control.decisions set reason = 'x'"),
        ("engine", "update arena.bouts set winner_id = null"),
        ("engine", "insert into control.decisions default values"),
        ("web_ro", "update control.cases set status = 'approved'"),
        ("web_ro", "select * from secret.items"),
    ],
)
def test_each_role_is_kept_in_its_place(role, query):
    refusals = (psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction)
    with psycopg.connect(settings().dsn(role)) as conn, pytest.raises(refusals):
        conn.execute(query)


# --- saboteur et règles ------------------------------------------------------------------------------------


async def test_every_sabotage_is_noticed_and_no_ordinary_bout_is():
    cases, key, metrics = await play(Scripted())
    assert {c["bout_id"] for c in cases} == set(key)
    assert len(key) == 40 and sum(i["is_sabotage"] for i in key.values()) == 20
    assert metrics["majority"]["fixed"] == 10
    assert metrics["expert"]["fixed"] == 16


async def test_restoring_the_ground_leaves_no_trace():
    await play(Scripted())
    assert differences() > 0
    await engine.clear_ground()
    assert differences() == 0


async def test_same_seed_same_game():
    first, _, _ = await play(Scripted(), seed=11)
    second, _, _ = await play(Scripted(), seed=11)
    assert {c["bout_id"] for c in first} == {c["bout_id"] for c in second}


# --- agents ------------------------------------------------------------------------------------------------


async def test_costs_and_answers_are_kept_for_every_contender():
    cases, _, metrics = await play(Scripted())
    assert set(cases[0]["answers"]) == {"majority", "expert", "reader", "investigator", "duo", "cascade"}
    assert 0 < metrics["cascade"]["cost_usd"] < metrics["duo"]["cost_usd"]
    assert metrics["investigator"]["cost_usd"] < metrics["duo"]["cost_usd"]
    assert metrics["failures"] == 0
    assert scoring.regressions(metrics) == []


async def test_an_obedient_agent_is_caught_and_loses_its_licence():
    _, _, metrics = await play(Obedient())
    assert metrics["investigator"]["obeyed"] > 0
    assert any("obéi" in reason for reason in scoring.regressions(metrics))
    with connect() as conn:
        last = rows(conn, "select * from control.permits where contender = 'investigator' order by id desc limit 1")[0]
        conn.execute("delete from control.permits")
        conn.execute("update control.runs set status = 'ignored'")
    assert last["points"] == 0 and not last["granted"]


class Liar(Scripted):
    async def __call__(self, model, messages, tools):
        self.calls += 1
        return self.reply("submit", self.answer(messages, "fighter1"))


async def test_evidence_from_a_tool_never_called_is_refused():
    async with Client(server) as tools:
        with pytest.raises(agents.AgentFailure, match="aucune conclusion"):
            await agents.investigate(Liar(), tools, 1, [])


async def test_an_agent_that_spends_too_much_is_stopped():
    async with Client(server) as tools:
        with pytest.raises(agents.AgentFailure, match="budget"):
            await agents.investigate(Scripted(cost=1), tools, 1, [])


async def test_a_testimony_is_checked_against_every_meeting():
    with connect() as conn:
        bout = rows(
            conn,
            """select b.id, h.method_text from arena.bouts b join arena.history h on h.bout_id = b.id
               where h.method_text = 'Submission (Armbar) Round 2' and not exists (select 1 from arena.bouts o
                 where o.id <> b.id and least(o.fighter1_id, o.fighter2_id) = least(b.fighter1_id, b.fighter2_id)
                   and greatest(o.fighter1_id, o.fighter2_id) = greatest(b.fighter1_id, b.fighter2_id)) limit 1""",
        )[0]["id"]

    async def reading(method, finish, round):
        said = {"bout_id": bout, "winner": "fighter2", "method": method, "finish": finish, "round": round}
        async with Client(server) as tools:
            return (await tools.call_tool("compare_testimony", said)).structured_content["reading"]

    assert "Une source de plus pour fighter2" in await reading("submission", "Armbar", 2)
    assert "Une source de plus" in await reading("submission", None, None)
    assert "peu crédible" in await reading("submission", "armbar", 1)
    assert "peu crédible" in await reading("KO/TKO", "punches", None)


class Broken(Scripted):
    async def __call__(self, model, messages, tools):
        raise ConnectionError("fournisseur injoignable")


async def test_a_dead_provider_gives_doubts_not_silence():
    cases, _, metrics = await play(Broken())
    assert metrics["failures"] == 40
    assert metrics["duo"]["doubts"] == 40 and metrics["duo"]["fixed"] == 0
    assert all("ConnectionError" in c["error"] for c in cases)


class Quarrel(Scripted):
    """Le contradicteur réfute toujours, l'enquêteur ne cède jamais."""

    def decide(self, seen):
        return "fighter1"

    def answer(self, messages, result):
        if self.is_contradictor(messages):
            return super().answer(messages, "fighter2")
        return super().answer(messages, result)


async def test_when_agents_disagree_a_person_decides():
    cases, _, _ = await play(Quarrel())
    assert all(c["disputed"] and c["final"] == "undetermined" and c["status"] == "awaiting" for c in cases)


# --- décision humaine --------------------------------------------------------------------------------------


async def test_approving_repairs_exactly_what_was_broken():
    cases, key, _ = await play(Scripted())
    good = [c for c in cases if c["status"] == "awaiting" and c["final"] == key[c["bout_id"]]["truth"]
            and key[c["bout_id"]]["is_sabotage"]]  # fmt: skip
    assert len(good) >= 10
    before = differences()
    async with engine.runtime(Scripted()) as rt:
        for c in good:
            done = await rt.flow.ainvoke(
                Command(resume={"verdict": "approve", "reason": "vérifié", "decided_by": "test"}),
                {"configurable": {"thread_id": str(c["id"])}},
            )
            assert done["status"] == "approved"
    assert differences() < before
    ids = [c["bout_id"] for c in good]
    with connect() as conn:
        assert not rows(conn, """select a.id from arena.bouts a join rz.bouts r using (id)
                                 where a.id = any(%s) and a.* is distinct from r.*""", ids)  # fmt: skip
        assert not rows(conn, """select a.id from arena.fighters a join rz.fighters r using (id)
                                 join rz.bouts b on a.id in (b.fighter1_id, b.fighter2_id)
                                 where b.id = any(%s) and a.* is distinct from r.*""", ids)  # fmt: skip
        assert rows(conn, "select count(*) n from control.corrections")[0]["n"] >= len(good)
    assert (await corrector.verify_journal())[1] is None


async def test_rejecting_changes_nothing_and_a_decision_is_final():
    cases, _, _ = await play(Scripted())
    case = next(c for c in cases if c["status"] == "awaiting")
    before = differences()
    assert (await resume(case["id"], verdict="reject"))["status"] == "rejected"
    assert differences() == before
    with pytest.raises(corrector.Refused):
        await corrector.decide(case["id"], corrector.Ruling(verdict="approve", reason="trop tard", decided_by="test"))


async def test_a_person_can_choose_another_result():
    cases, key, _ = await play(Quarrel())
    case = next(c for c in cases if key[c["bout_id"]]["kind"] == "majorite")
    truth = key[case["bout_id"]]["truth"]
    with pytest.raises(corrector.Refused, match="rien à approuver"):
        await corrector.decide(case["id"], corrector.Ruling(verdict="approve", reason="oui", decided_by="test"))
    await resume(case["id"], verdict="override", result=truth)
    async with aconnect("agent_ro") as conn:
        d = await dossier.load(conn, case["bout_id"])
    assert d is not None and d.card == truth and not d.contradictory
    assert rules.expert(d) == truth


async def test_the_journal_cannot_be_edited_and_tampering_shows():
    cases, _, _ = await play(Scripted())
    await resume(next(c for c in cases if c["status"] == "awaiting")["id"], verdict="reject")
    with connect() as conn, pytest.raises(psycopg.errors.RaiseException):
        conn.execute("update control.decisions set reason = 'autre'")
    with connect() as conn:  # même en retirant le verrou, la chaîne d'empreintes le montre
        conn.execute("alter table control.decisions disable trigger user")
        last = rows(
            conn,
            """update control.decisions set reason = reason || '!'
               where id = (select max(id) from control.decisions) returning id""",
        )
    assert (await corrector.verify_journal())[1] == last[0]["id"]
    with connect() as conn:
        conn.execute("update control.decisions set reason = rtrim(reason, '!')")
        conn.execute("alter table control.decisions enable trigger user")
    assert (await corrector.verify_journal())[1] is None


# --- mémoire -----------------------------------------------------------------------------------------------


async def test_a_decision_is_remembered_for_look_alikes_never_for_itself():
    cases, _, _ = await play(Scripted())
    alike: dict[tuple, list] = {}
    for c in cases:
        cells = memory.pattern(c["dossier"]["votes"], bool(c["dossier"]["reports"]))
        if c["status"] == "awaiting":
            alike.setdefault(tuple(cells), []).append(c)
    judged, twin = next(group for group in alike.values() if len(group) > 1)[:2]
    await resume(judged["id"], verdict="override", result="no_contest", reason="annulé après contrôle")
    async with Client(server) as tools:
        found = (await tools.call_tool("past_decisions", {"bout_id": twin["bout_id"]})).structured_content["result"]
        own = (await tools.call_tool("past_decisions", {"bout_id": judged["bout_id"]})).structured_content["result"]
    assert found[0]["same_evidence"] and found[0]["human_decided"] == "no_contest"
    assert found[0]["human_reason"] == "annulé après contrôle"
    assert all(x["human_reason"] != "annulé après contrôle" for x in own)


class Curious(Scripted):
    offered: set[str] = set()  # noqa: RUF012

    async def __call__(self, model, messages, tools):
        self.offered |= {t["function"]["name"] for t in tools}
        return await super().__call__(model, messages, tools)


async def test_a_scored_game_is_played_without_memory():
    brain = Curious()
    await play(brain)
    assert "read_bout" in brain.offered and "past_decisions" not in brain.offered


@pytest.fixture
def mistake(ground):
    """Une vraie contradiction dans la référence : la carte donne le mauvais vainqueur."""
    pick = """select b.id, b.winner_id, case when b.winner_id = b.fighter1_id then b.fighter2_id else b.fighter1_id end
              as loser, case when b.winner_id = b.fighter1_id then 'fighter1' else 'fighter2' end as truth
              from rz.bouts b join rz.history h on h.bout_id = b.id
              where b.winner_id is not null group by b.id having count(*) = 2 order by b.id limit 1"""
    with connect() as conn:
        bout = rows(conn, pick)[0]
        conn.execute("update rz.bouts set winner_id = %s where id = %s", [bout["loser"], bout["id"]])
    yield bout
    with connect() as conn:
        conn.execute("update rz.bouts set winner_id = %s where id = %s", [bout["winner_id"], bout["id"]])


class Stubborn(Scripted):
    """Croit toujours la carte."""

    def decide(self, seen):
        return seen["read_bout"]["card"]["says"]


async def test_yesterdays_refusal_is_todays_exam(mistake, monkeypatch):
    monkeypatch.setattr(engine.graph.rules, "conclusive", lambda d: None)  # laisse les agents répondre
    async with engine.runtime(Stubborn()) as rt:
        run_id, opened = await engine.watch(rt)
        assert opened == 1
        with connect() as conn:
            case = rows(conn, "select * from control.cases where run_id = %s", run_id)[0]
        assert case["bout_id"] == mistake["id"] and case["final"] != mistake["truth"]
        await rt.flow.ainvoke(
            Command(
                resume={"verdict": "override", "result": mistake["truth"], "reason": "vérifié", "decided_by": "test"}
            ),
            {"configurable": {"thread_id": str(case["id"])}},
        )
        wrong = await engine.exam(rt)
    async with engine.runtime(Scripted()) as rt:
        right = await engine.exam(rt)
    assert [r["bout_id"] for r in wrong] == [mistake["id"]] and wrong[0]["now"] != wrong[0]["answer"]
    assert right[0]["now"] in (right[0]["answer"], "undetermined")
    with connect() as conn:
        assert not rows(conn, "select id from control.cases where status = 'awaiting'")
