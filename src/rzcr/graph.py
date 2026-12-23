"""Le parcours d'un dossier, avec LangGraph.

tri → lecture du visiteur → enquête → contradiction → (révision) → conclusion → [pause : une personne] → correction

L'état est gardé dans PostgreSQL à chaque étape. La pause peut durer des jours et survivre à un redémarrage.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from mcp import Client
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from . import agents, corrector, dossier, rules, witness
from .config import settings
from .db import aconnect
from .llm import Brain
from .verdicts import Challenge, Claim, Step


class Opened(TypedDict):
    case_id: str
    bout_id: int
    signals: list[str]
    mode: Literal["bench", "watch"]


class State(Opened, total=False):
    sure: str | None
    asked: bool  # un lecteur était disponible : il compte parmi les concurrents
    heard: str | None  # le résultat qu'un témoin vérifié fait pencher
    hearing: str | None
    unread: str | None  # la panne du lecteur, s'il y en a une
    claim: dict[str, Any] | None
    challenge: dict[str, Any] | None
    revision: dict[str, Any] | None
    error: str | None
    status: str


Update = dict[str, Any]


def build(brain: Brain | None, tools: Client, saver: BaseCheckpointSaver | None = None) -> Any:
    """`brain` vaut None quand aucun modèle n'est réglé : les règles trient, et le reste attend une personne."""

    async def triage(state: State) -> Update:
        async with aconnect("engine") as conn:
            d = await dossier.load(conn, state["bout_id"])
        return {"sure": rules.conclusive(d) if d else None, "claim": None, "challenge": None, "revision": None,
                "asked": brain is not None, "heard": None, "hearing": None, "unread": None}  # fmt: skip

    async def listen(state: State) -> Update:
        async with aconnect("engine") as conn:
            d = await dossier.load(conn, state["bout_id"])
        if brain is None or d is None or not witness.useful(d):
            return {}
        found: set[str] = set()
        reading = ""
        for body in d.reports:
            try:
                said, step = await witness.read(brain, body)
            except Exception as error:  # sans lecture, les règles répondent seules
                return {"unread": await _failed(state, "reader", error)}
            async with aconnect("engine") as conn:
                hearing = await witness.weigh(conn, d, said)
            reading = hearing.reading
            if hearing.counts_for:
                found.add(hearing.counts_for)
            content = {"summary": reading, "heard": hearing.counts_for, "said": said.model_dump()}
            await _turn(state, "reader", "testimony", content, step, reader_model())
        return {"heard": found.pop() if len(found) == 1 else None, "hearing": reading}

    def after_listening(state: State) -> str:
        has_agents = brain is not None and settings().investigator_model and settings().contradictor_model
        # La cascade : pas d'enquête quand un calcul, ou un témoin vérifié, suffit.
        if not has_agents or (state["mode"] == "watch" and (state.get("sure") or state.get("heard"))):
            return "conclude"
        return "investigate"

    async def investigate(state: State) -> Update:
        assert brain is not None  # noqa: S101 - garanti par after_triage
        try:
            claim, step = await agents.investigate(
                brain, tools, state["bout_id"], state["signals"], state["mode"] != "bench"
            )
        except Exception as error:
            return {"error": await _failed(state, "investigator", error)}
        await _turn(state, "investigator", "claim", claim.model_dump(), step, settings().investigator_model)
        return {"claim": claim.model_dump()}

    async def contradict(state: State) -> Update:
        assert brain is not None and state.get("claim")  # noqa: S101
        try:
            challenge, step = await agents.contradict(
                brain, tools, state["bout_id"], Claim.model_validate(state.get("claim")), state["mode"] != "bench"
            )
        except Exception as error:
            return {"error": await _failed(state, "contradictor", error)}
        await _turn(state, "contradictor", "challenge", challenge.model_dump(), step, settings().contradictor_model)
        return {"challenge": challenge.model_dump()}

    def after_challenge(state: State) -> str:
        if state.get("error"):
            return "conclude"
        return "revise" if _disagree(state) else "conclude"

    async def revise(state: State) -> Update:
        assert brain is not None  # noqa: S101
        try:
            claim, step = await agents.revise(
                brain,
                tools,
                state["bout_id"],
                Claim.model_validate(state.get("claim")),
                Challenge.model_validate(state.get("challenge")),
                state["mode"] != "bench",
            )
        except Exception as error:
            return {"error": await _failed(state, "investigator", error)}
        await _turn(state, "investigator", "revision", claim.model_dump(), step, settings().investigator_model)
        return {"revision": claim.model_dump()}

    async def conclude(state: State) -> Update:
        async with aconnect("engine") as conn:
            d = await dossier.load(conn, state["bout_id"])
            assert d is not None  # noqa: S101
            answers = answers_of(d, state)
            final, by, confidence, summary = _final(state, d)
            disputed = by == "desaccord"
            # Rien à écrire et rien de contradictoire : inutile de déranger quelqu'un.
            settled = final == d.card and not d.contradictory
            status = "closed" if settled else "awaiting"
            await conn.execute(
                """update control.cases set final = %s, resolved_by = %s, confidence = %s, summary = %s, disputed = %s,
                          answers = %s, status = %s, error = %s, updated_at = now() where id = %s""",
                [final, by, confidence, summary, disputed, json.dumps(answers), status,
                 state.get("error") or state.get("unread"),
                 state["case_id"]],
            )  # fmt: skip
            await conn.commit()
        return {"status": status}

    def after_conclusion(state: State) -> str:
        return "human" if state.get("status") == "awaiting" else END

    async def human(state: State) -> Update:
        ruling = interrupt({"case_id": state["case_id"]})
        done = await corrector.decide(state["case_id"], corrector.Ruling.model_validate(ruling))
        return {"status": done["status"]}

    flow = StateGraph(State)
    for node in (triage, listen, investigate, contradict, revise, conclude, human):
        flow.add_node(node.__name__, node)
    flow.add_edge(START, "triage")
    flow.add_edge("triage", "listen")
    flow.add_conditional_edges("listen", after_listening, ["investigate", "conclude"])
    flow.add_conditional_edges(
        "investigate", lambda s: "conclude" if s.get("error") else "contradict", ["contradict", "conclude"]
    )
    flow.add_conditional_edges("contradict", after_challenge, ["revise", "conclude"])
    flow.add_edge("revise", "conclude")
    flow.add_conditional_edges("conclude", after_conclusion, ["human", END])
    flow.add_edge("human", END)
    return flow.compile(checkpointer=saver)


def _disagree(state: State) -> bool:
    claim, challenge = state.get("claim"), state.get("challenge")
    return bool(
        claim and challenge and challenge["verdict"] == "refuted" and challenge["better_result"] != claim["true_result"]
    )


def duo_answer(state: State) -> str:
    """Les deux agents doivent tomber d'accord. Sinon personne ne tranche à leur place : c'est un doute."""
    claim, revision, challenge = state.get("claim"), state.get("revision"), state.get("challenge")
    if not claim or state.get("error"):
        return "undetermined"
    if not _disagree(state):
        return claim["true_result"]
    if revision and challenge and revision["true_result"] == challenge["better_result"]:
        return revision["true_result"]
    return "undetermined"


def answers_of(d: dossier.Dossier, state: State) -> dict[str, str]:
    """La réponse de chaque concurrent sur le même dossier."""
    answers = {"majority": rules.majority(d), "expert": rules.expert(d)}
    if state.get("asked"):
        answers["reader"] = state.get("sure") or state.get("heard") or answers["expert"]
    if state.get("claim") or state.get("error"):
        claim = state.get("claim")
        answers["investigator"] = claim["true_result"] if claim else "undetermined"
        answers["duo"] = duo_answer(state)
        answers["cascade"] = state.get("sure") or state.get("heard") or answers["duo"]
    return answers


def _final(state: State, d: dossier.Dossier) -> tuple[str, str, float | None, str]:
    claim = state.get("revision") or state.get("claim")
    if claim is None and (sure := state.get("sure")):
        source = "les bilans notés chez les adversaires" if d.votes["seen1"] or d.votes["seen2"] else "les sources"
        return sure, "regles", None, f"Tranché sans IA : {source} donnent un seul résultat possible."
    if heard := state.get("heard"):
        return heard, "lecteur", None, state.get("hearing") or ""
    if state.get("error"):
        return "undetermined", "panne", None, "Un agent s'est arrêté avant la fin. À trancher à la main."
    if claim is None:
        return "undetermined", "personne", None, "Les règles ne suffisent pas, et aucun enquêteur n'est réglé."
    answer = duo_answer(state)
    if answer == "undetermined" and _disagree(state):
        return answer, "desaccord", None, "Les deux agents ne sont pas d'accord. " + claim["summary"]
    return answer, "agents", claim["confidence"], claim["summary"]


async def _turn(state: State, agent: str, kind: str, content: dict[str, Any], step: Step, model: str) -> None:
    async with aconnect("engine") as conn:
        await conn.execute(
            """insert into control.turns (case_id, agent, kind, content, tool_calls, model, cost_usd, tokens_in,
                                          tokens_out, latency_ms, trace_id)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [state["case_id"], agent, kind, json.dumps(content), json.dumps(step.tool_calls), model, step.cost_usd,
             step.tokens_in, step.tokens_out, step.latency_ms, step.trace_id],
        )  # fmt: skip
        await conn.execute(
            """update control.cases set cost_usd = cost_usd + %s, tokens_in = tokens_in + %s,
                      tokens_out = tokens_out + %s, latency_ms = latency_ms + %s, updated_at = now() where id = %s""",
            [step.cost_usd, step.tokens_in, step.tokens_out, step.latency_ms, state["case_id"]],
        )
        await conn.commit()


async def _failed(state: State, agent: str, error: Exception) -> str:
    """Une panne ne disparaît pas : elle est écrite, et ce qu'elle a coûté aussi."""
    reason = f"{type(error).__name__} : {str(error)[:300]}"
    step = error.step if isinstance(error, agents.AgentFailure) else Step()
    s = settings()
    model = {"investigator": s.investigator_model, "contradictor": s.contradictor_model}.get(agent) or reader_model()
    await _turn(state, agent, "failure", {"reason": reason}, step, model)
    return reason


def reader_model() -> str:
    return settings().reader_model or settings().investigator_model


@asynccontextmanager
async def checkpoints() -> AsyncIterator[AsyncPostgresSaver]:
    kwargs = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row, "options": "-csearch_path=graph"}
    async with AsyncConnectionPool(settings().dsn("engine"), min_size=1, max_size=6, kwargs=kwargs) as pool:
        saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
        await saver.setup()
        yield saver
