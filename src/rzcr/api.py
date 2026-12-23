"""L'API des décisions. L'interface lit le suivi par Prisma, mais ne peut agir qu'ici."""

import asyncio
import random
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from langgraph.types import Command
from pydantic import BaseModel

from . import corrector, engine, guard
from .config import settings
from .db import aconnect


class Work(BaseModel):
    kind: Literal["bench", "watch"]
    seed: int | None = None
    adapt: bool = False


class Desk:
    """Un seul travail à la fois : ils partagent la même copie de travail."""

    def __init__(self, rt: engine.Runtime):
        self.rt = rt
        self.task: asyncio.Task[Any] | None = None
        self.log: list[str] = []
        self.lock = asyncio.Lock()

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def start(self, work: Work) -> None:
        self.log = []
        self.task = asyncio.create_task(self._run(work))

    async def _run(self, work: Work) -> None:
        try:
            if work.kind == "watch":
                _, opened = await engine.watch(self.rt, say=self.log.append)
                self.log.append(f"Surveillance terminée : {opened} dossiers.")
            else:
                seed = random.SystemRandom().randrange(1_000_000) if work.seed is None else work.seed
                await engine.bench(self.rt, seed, adapt=work.adapt, say=self.log.append)
                self.log.append("Partie terminée.")
        except Exception as error:
            self.log.append(f"Échec : {type(error).__name__} : {error}")
            raise


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with engine.runtime() as rt:
        app.state.desk = Desk(rt)
        yield


async def allowed(authorization: Annotated[str, Header()] = "") -> None:
    if not secrets.compare_digest(authorization.encode(), f"Bearer {settings().api_key}".encode()):
        raise HTTPException(401, "clé absente ou fausse")


def desk(request: Request) -> Desk:
    return request.app.state.desk


Office = Annotated[Desk, Depends(desk)]
app = FastAPI(title="RZ Control Room", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/activity", dependencies=[Depends(allowed)])
async def activity(office: Office) -> dict[str, Any]:
    return {"busy": office.busy, "log": office.log[-8:], "has_model": office.rt.has_brain,
            "guard": await guard.on_duty() is not None}  # fmt: skip


@app.post("/work", status_code=202, dependencies=[Depends(allowed)])
async def work(order: Work, office: Office) -> dict[str, bool]:
    async with office.lock:
        if office.busy:
            raise HTTPException(409, "un travail est déjà en cours")
        if await guard.on_duty():
            raise HTTPException(409, "la garde en direct occupe la copie de travail")
        office.start(order)
    return {"started": True}


@app.get("/cases/{bout_id}/preview", dependencies=[Depends(allowed)])
async def preview(bout_id: int, result: corrector.Target) -> list[dict[str, Any]]:
    async with aconnect("corrector") as conn:
        try:
            return await corrector.preview(conn, bout_id, result)
        except corrector.Refused as error:
            raise HTTPException(404, str(error)) from error


@app.post("/cases/{case_id}/decision", dependencies=[Depends(allowed)])
async def decide(case_id: str, ruling: corrector.Ruling, office: Office) -> dict[str, Any]:
    """Réveille le dossier là où LangGraph l'avait mis en pause."""
    async with office.lock:
        if office.busy:
            raise HTTPException(409, "attends la fin du travail en cours")
        thread = {"configurable": {"thread_id": case_id}}
        if "human" not in (await office.rt.flow.aget_state(thread)).next:
            raise HTTPException(409, "ce dossier n'attend pas de décision")
        try:
            done = await office.rt.flow.ainvoke(Command(resume=ruling.model_dump()), thread)
        except corrector.Refused as error:
            raise HTTPException(409, str(error)) from error
    return {"status": done["status"]}


@app.get("/cases/{case_id}/reveal", dependencies=[Depends(allowed)])
async def reveal(case_id: str) -> dict[str, Any] | None:
    """Le corrigé du saboteur, seulement une fois le dossier refermé."""
    async with aconnect("engine") as conn:
        return await (
            await conn.execute(
                """select i.kind, i.is_sabotage, i.truth from control.cases c
                   join control.runs r on r.id = c.run_id
                   join secret.items i on i.run_id = r.game_id and i.bout_id = c.bout_id
                   where c.id = %s and c.status not in ('open', 'awaiting')""",
                [case_id],
            )
        ).fetchone()


@app.get("/runs/{run_id}/terrain", dependencies=[Depends(allowed)])
async def terrain(run_id: UUID) -> list[dict[str, Any]]:
    """Où étaient les pièges, une fois la partie finie."""
    found = await engine.terrain(run_id)
    if found is None:
        raise HTTPException(404, "partie inconnue ou pas finie")
    return found


@app.get("/journal", dependencies=[Depends(allowed)])
async def journal() -> dict[str, Any]:
    total, broken = await corrector.verify_journal()
    return {"decisions": total, "broken_at": broken}
