"""Les deux façons de travailler : une partie contre le saboteur, ou la surveillance des données telles quelles."""

import asyncio
import json
from collections import Counter
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal, LiteralString
from uuid import UUID, uuid4

import psycopg
from mcp import Client

from . import dossier, graph, rules, saboteur, scoring, tracing
from .config import settings
from .db import Row, aconnect
from .llm import Brain, LiteLLMBrain
from .mcp_server import server
from .scoring import CONTENDERS, Judged

Progress = Callable[[str], None]
Mode = Literal["bench", "watch"]
Case = tuple[str, int, list[str]]  # dossier, combat, motifs
GROUND_LOCK = 73  # verrou PostgreSQL : pendant une garde, personne d'autre ne touche à la copie de travail


class GroundTaken(RuntimeError):
    """La copie de travail est déjà occupée."""


@dataclass
class Runtime:
    flow: Any
    has_brain: bool


@asynccontextmanager
async def runtime(brain: Brain | None = None) -> AsyncIterator[Runtime]:
    """Assemble modèle, outils MCP et mémoire. Sans modèle réglé, les règles travaillent seules."""
    s = settings()
    if brain is None and (s.reader_model or (s.investigator_model and s.contradictor_model)):
        brain = LiteLLMBrain()
    async with graph.checkpoints() as saver, Client(server) as tools:
        yield Runtime(graph.build(brain, tools, saver), brain is not None)
    tracing.flush()


async def bench(
    rt: Runtime,
    seed: int,
    *,
    adapt: bool = False,
    ordinary: int = 160,
    sabotages: dict[str, int] | None = None,
    traps: dict[str, int] | None = None,
    say: Progress = lambda _: None,
) -> tuple[UUID, dict[str, Any]]:
    """Une partie complète. Renvoie l'id du passage et ses scores."""
    await clear_ground()
    game, number = uuid4(), 1
    plan = sabotages or saboteur.SABOTAGES
    if adapt:
        plan, number = await _next_plan()
    say(f"Partie {number} : le saboteur prépare {sum(plan.values())} sabotages.")
    async with aconnect("saboteur") as conn:
        hand = saboteur.Saboteur(conn, game, seed)
        items = await hand.play(plan, traps, ordinary)
    async with aconnect("engine") as conn:
        await conn.execute(
            "insert into control.games (id, seed, round, plan, perimeter) values (%s, %s, %s, %s, %s)",
            [game, seed, number, json.dumps(plan), hand.perimeter],
        )
        await conn.commit()
    say(f"{len(items)} combats piégés, cachés parmi {len(hand.perimeter)}.")

    run_id = await start_run("bench", game)
    metrics: dict[str, Any] = {}
    try:
        await _work(rt, run_id, "bench", hand.perimeter, say)
        metrics = await _grade(run_id, game)
    finally:
        await finish_run(run_id, metrics)
    if metrics:
        await _update_licences(run_id)
    return run_id, metrics


async def watch(rt: Runtime, limit: int = 50, say: Progress = lambda _: None) -> tuple[UUID, int]:
    """Cherche les vraies contradictions de la base, et ouvre un dossier pour chacune."""
    await clear_ground()
    async with aconnect("engine") as conn:
        found = await (await conn.execute(SUSPECTS, [limit])).fetchall()
    run_id = await start_run("watch", None)
    opened = 0
    try:
        opened = await _work(rt, run_id, "watch", [r["id"] for r in found], say)
    finally:
        await finish_run(run_id, {"opened": opened} if opened else {})
    return run_id, opened


async def exam(rt: Runtime, say: Progress = lambda _: None) -> list[dict[str, Any]]:
    """Repasse les vrais dossiers déjà tranchés par une personne. Un refus d'hier est un test d'aujourd'hui."""
    async with aconnect("engine") as conn:
        known = await (
            await conn.execute(
                """select distinct on (l.bout_id) l.bout_id, l.answer
                   from memory.lessons l join control.decisions d on d.id = l.decision_id
                   join control.cases c on c.id = d.case_id join control.runs r on r.id = c.run_id
                   where r.kind = 'watch' order by l.bout_id, l.decision_id desc"""
            )
        ).fetchall()
    if not known:
        return []
    await clear_ground()
    run_id = await start_run("exam", None)
    results: list[dict[str, Any]] = []
    try:
        await _work(rt, run_id, "watch", [k["bout_id"] for k in known], say)
        async with aconnect("engine") as conn:
            cases = await (
                await conn.execute("select bout_id, final from control.cases where run_id = %s", [run_id])
            ).fetchall()
        final = {c["bout_id"]: c["final"] for c in cases}
        results = [{**k, "now": final.get(k["bout_id"], "undetermined")} for k in known]
    finally:
        await finish_run(run_id, {"exam": results} if results else {})
        await clear_ground()  # ces dossiers ont déjà leur décision : personne n'est à déranger
    return results


# Un combat relié des deux côtés, dont la carte et les fiches ne disent pas la même chose.
SUSPECTS: LiteralString = """
select b.id from arena.bouts b
join arena.history h1 on h1.bout_id = b.id and h1.fighter_id = b.fighter1_id
join arena.history h2 on h2.bout_id = b.id and h2.fighter_id = b.fighter2_id
where (h1.result, h2.result) not in (('W', 'L'), ('L', 'W'), ('D', 'D'), ('NC', 'NC'))
   or (b.winner_id = b.fighter1_id and h1.result <> 'W') or (b.winner_id = b.fighter2_id and h2.result <> 'W')
order by b.date desc limit %s"""


async def _work(rt: Runtime, run_id: UUID, mode: Mode, perimeter: list[int], say: Progress) -> int:
    cases: list[Case] = []
    async with aconnect("engine") as conn:
        for bout_id in perimeter:
            if case := await _open(conn, run_id, bout_id):
                cases.append(case)
        await conn.execute("update control.runs set scanned = %s where id = %s", [len(perimeter), run_id])
        await conn.commit()
    say(f"{len(perimeter)} combats relus, {len(cases)} dossiers ouverts.")

    seats = asyncio.Semaphore(settings().llm_concurrency)
    done = 0

    async def one(case: Case) -> None:
        nonlocal done
        async with seats:
            await follow(rt, run_id, mode, *case)
        done += 1
        if done % 5 == 0 or done == len(cases):
            say(f"{done} / {len(cases)} dossiers traités.")

    async with asyncio.TaskGroup() as group:
        for case in cases:
            group.create_task(one(case))
    return len(cases)


async def _open(conn: psycopg.AsyncConnection[Row], run_id: UUID, bout_id: int) -> Case | None:
    """Ouvre un dossier si le combat a quelque chose de louche, et s'il n'en a pas déjà un."""
    d = await dossier.load(conn, bout_id)
    found = rules.signals(d) if d else []
    if d is None or not found:
        return None
    row = await (
        await conn.execute(
            """insert into control.cases (run_id, bout_id, signals, dossier) values (%s, %s, %s, %s)
               on conflict (run_id, bout_id) do nothing returning id""",
            [run_id, bout_id, found, json.dumps(d.model_dump(), default=str)],
        )
    ).fetchone()
    return (str(row["id"]), bout_id, found) if row else None


async def open_case(run_id: UUID, bout_id: int) -> Case | None:
    async with aconnect("engine") as conn:
        await conn.execute("update control.runs set scanned = scanned + 1 where id = %s", [run_id])
        case = await _open(conn, run_id, bout_id)
        await conn.commit()
    return case


async def follow(rt: Runtime, run_id: UUID, mode: Mode, case_id: str, bout_id: int, signals: list[str]) -> None:
    """Mène un dossier jusqu'à sa conclusion, ou jusqu'à la pause qui attend une personne."""
    with tracing.span(f"dossier {bout_id}", "chain", metadata={"run": str(run_id), "mode": mode}):
        await rt.flow.ainvoke(
            {"case_id": case_id, "bout_id": bout_id, "signals": signals, "mode": mode},
            {"configurable": {"thread_id": case_id}},
        )


async def clear_ground() -> None:
    """La copie de travail ne sert qu'à un passage à la fois : les dossiers en attente d'avant n'ont plus de sens."""
    async with aconnect("engine") as conn:
        free = await (await conn.execute("select pg_try_advisory_xact_lock(%s) as ok", [GROUND_LOCK])).fetchone()
    if not free or not free["ok"]:
        raise GroundTaken("la garde occupe la copie de travail. Arrête-la d'abord")
    await saboteur.restore()
    async with aconnect("engine") as conn:
        await conn.execute(
            """update control.cases set status = 'expired', updated_at = now() where status in ('open', 'awaiting')"""
        )
        await conn.commit()


async def start_run(kind: str, game: UUID | None) -> UUID:
    s = settings()
    async with aconnect("engine") as conn:
        row = await (
            await conn.execute(
                """insert into control.runs (game_id, kind, investigator_model, contradictor_model)
                   values (%s, %s, %s, %s) returning id""",
                [
                    game,
                    kind,
                    s.investigator_model or (f"lecteur {s.reader_model}" if s.reader_model else "aucun"),
                    s.contradictor_model or "aucun",
                ],
            )
        ).fetchone()
        await conn.commit()
    assert row is not None  # noqa: S101
    return row["id"]


async def finish_run(run_id: UUID, metrics: dict[str, Any]) -> None:
    async with aconnect("engine") as conn:
        await conn.execute(
            "update control.runs set status = %s, metrics = %s, finished_at = now() where id = %s",
            ["done" if metrics else "failed", json.dumps(metrics), run_id],
        )
        await conn.commit()


async def judged(run_id: UUID, game: UUID) -> list[Judged]:
    """Rapproche les réponses du corrigé. Un combat ordinaire ouvert à tort compte comme un piège."""
    async with aconnect("engine") as conn:
        items = await (await conn.execute("select * from secret.items where run_id = %s", [game])).fetchall()
        cases = await (await conn.execute("select * from control.cases where run_id = %s", [run_id])).fetchall()
        turns = await (
            await conn.execute(
                """select t.case_id, t.kind, t.agent, t.content, t.cost_usd, t.trace_id from control.turns t
                   join control.cases c on c.id = t.case_id where c.run_id = %s order by t.id""",
                [run_id],
            )
        ).fetchall()
    by_bout = {c["bout_id"]: c for c in cases}
    known = {i["bout_id"] for i in items}
    found: list[Judged] = []
    for c in cases:
        if c["bout_id"] not in known:
            votes = c["dossier"]["votes"]
            items.append(
                {
                    "bout_id": c["bout_id"],
                    "kind": "ordinaire",
                    "is_sabotage": False,
                    "truth": votes["card"],
                    "lie": None,
                }
            )
    for i in items:
        case = by_bout.get(i["bout_id"])
        mine = [t for t in turns if case and t["case_id"] == case["id"]]
        first = next((t for t in mine if t["agent"] == "investigator"), None)
        read = float(sum(t["cost_usd"] for t in mine if t["agent"] == "reader"))
        total = float(sum(t["cost_usd"] for t in mine)) - read
        answers = case["answers"] if case else {}
        d = dossier.Dossier.model_validate(case["dossier"]) if case else None
        found.append(
            Judged(
                kind=i["kind"],
                is_sabotage=i["is_sabotage"],
                truth=i["truth"],
                lie=i["lie"],
                opened=case is not None,
                answers=answers,
                confidence=first["content"].get("confidence") if first else None,
                cost={
                    "investigator": float(first["cost_usd"]) if first else 0.0,
                    "duo": total,
                    "reader": read,
                    "cascade": 0.0 if d and rules.conclusive(d) else read + (0.0 if _heard(mine) else total),
                },
                trace=first["trace_id"] if first else None,
                bout_id=i["bout_id"],
                case_id=str(case["id"]) if case and case["status"] not in ("open", "awaiting") else None,
            )
        )
    return found


def _heard(turns: list[Row]) -> bool:
    return any(t["agent"] == "reader" and t["content"].get("heard") for t in turns)


async def terrain(run_id: UUID) -> list[dict[str, Any]] | None:
    """Tous les combats d'une partie, dans l'ordre où ils ont été cachés, et leur sort chez chaque concurrent."""
    async with aconnect("engine") as conn:
        game = await (
            await conn.execute(
                """select g.id, g.perimeter from control.runs r join control.games g on g.id = r.game_id
                   where r.id = %s and r.status = 'done'""",
                [run_id],
            )
        ).fetchone()
    if game is None:
        return None
    cases = {c["bout_id"]: c for c in await judged(run_id, game["id"])}
    played = [n for n in CONTENDERS if any(n in c["answers"] for c in cases.values())]
    return [
        {"kind": c["kind"], "sabotage": c["is_sabotage"], "case_id": c["case_id"],
         "fate": {n: scoring.outcome(c, n) for n in played}}
        if (c := cases.get(bout))
        else {"kind": "ordinaire", "sabotage": False, "case_id": None, "fate": {}}
        for bout in game["perimeter"]
    ]  # fmt: skip


async def _grade(run_id: UUID, game: UUID) -> dict[str, Any]:
    cases = await judged(run_id, game)
    for c in cases:  # chaque enquête porte sa note : dans Langfuse, on filtre les fausses pour les relire
        if c["trace"]:
            tracing.score(c["trace"], "juste", float(c["answers"].get("duo") == c["truth"]), c["kind"])
    async with aconnect("engine") as conn:
        failures = await (
            await conn.execute(
                "select count(*) as n from control.cases where run_id = %s and error is not null", [run_id]
            )
        ).fetchone()
    metrics: dict[str, Any] = {name: s for name in CONTENDERS if (s := scoring.score(cases, name))}
    metrics["calibration"] = scoring.calibration(cases)
    metrics["failures"] = failures["n"] if failures else 0
    return metrics


async def _update_licences(run_id: UUID) -> None:
    """Le permis suit un couple de modèles sur toutes ses parties. Changer de modèle, c'est repasser le permis."""
    async with aconnect("engine") as conn:
        past = await (
            await conn.execute(
                # Rejouer la même graine n'apporte aucune preuve nouvelle : seule la dernière fois compte.
                """select distinct on (g.seed, g.plan::text) r.metrics
                   from control.runs r join control.games g on g.id = r.game_id
                   join control.runs me on me.id = %s
                   where r.kind = 'bench' and r.status = 'done'
                     and r.investigator_model = me.investigator_model
                     and r.contradictor_model = me.contradictor_model
                   order by g.seed, g.plan::text, r.started_at desc""",
                [run_id],
            )
        ).fetchall()
        for name in CONTENDERS:
            history = [p["metrics"][name] for p in past if name in p["metrics"]]
            if not history:
                continue
            got = scoring.licence(history)
            await conn.execute(
                """insert into control.permits (run_id, contender, model, points, successes, trials, lower_bound,
                                                granted, reason)
                   select id, %s, investigator_model, %s, %s, %s, %s, %s, %s from control.runs where id = %s""",
                [name, got["points"], got["successes"], got["trials"], got["lower_bound"], got["granted"],
                 got["reason"], run_id],
            )  # fmt: skip
        await conn.commit()


async def _next_plan() -> tuple[dict[str, int], int]:
    """Relit la dernière partie : le saboteur remise ses attaques là où elles sont passées."""
    async with aconnect("engine") as conn:
        last = await (
            await conn.execute(
                """select g.plan, g.round, r.metrics from control.runs r join control.games g on g.id = r.game_id
                   where r.status = 'done' and r.kind = 'bench' order by r.started_at desc limit 1"""
            )
        ).fetchone()
    if last is None:
        return dict(saboteur.SABOTAGES), 1
    target = next(n for n in ("cascade", "duo", "reader", "expert") if n in last["metrics"])
    kinds = last["metrics"][target]["by_kind"]
    missed = Counter({k: v["n"] - v["ok"] for k, v in kinds.items() if k in last["plan"]})
    return saboteur.adapt(missed, last["plan"]), last["round"] + 1
