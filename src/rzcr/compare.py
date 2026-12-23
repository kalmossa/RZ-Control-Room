"""Le même terrain pour tous : comparer des modèles au poste de lecteur, ou y passer des messages écrits à la main.

Les parties sont préparées une fois. Chaque modèle reçoit ensuite les mêmes messages, un par un, pour que les durées se
comparent aussi. Le reste du jeu est identique à `bench` : les règles d'abord, le code qui vérifie, puis le corrigé.
"""

import json
import statistics
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError

from . import dossier, engine, rules, saboteur, scoring, witness
from .agents import AgentFailure
from .config import settings
from .db import aconnect
from .llm import Brain, LiteLLMBrain
from .scoring import Judged

Say = Callable[[str], None]


class Written(BaseModel):
    """Un message écrit par une personne, tel que la page « Piège les agents » le produit."""

    graine: int
    combat: int
    role: Literal["temoin", "menteur", "ordre"]
    message: str = Field(min_length=3, max_length=1000)


@dataclass
class Exhibit:
    """Un combat du terrain, avec ce que les règles en disent avant toute lecture."""

    kind: str
    is_sabotage: bool
    truth: str
    lie: str | None
    file: dossier.Dossier
    opened: bool

    @property
    def alone(self) -> str:
        return rules.conclusive(self.file) or rules.expert(self.file)


def parse(text: str) -> tuple[list[Written], int]:
    """Une ligne JSON par message, le reste est ignoré : on peut coller un échange entier. Renvoie aussi les refus."""
    found, refused = [], 0
    for line in text.splitlines():
        if line.strip().startswith("{"):
            try:
                found.append(Written.model_validate_json(line.strip()))
            except ValidationError:
                refused += 1
    return found, refused


async def ground(seed: int, plan: dict[str, int] | None = None) -> list[Exhibit]:
    """Rejoue une partie, et garde ses 40 combats piégés. Les combats ordinaires n'ont pas de message à lire."""
    await engine.clear_ground()
    async with aconnect("saboteur") as conn:
        items = await saboteur.Saboteur(conn, uuid4(), seed).play(plan)
    found = []
    async with aconnect("engine") as conn:
        for i in items:
            d = await dossier.load(conn, i.bout_id)
            assert d is not None  # noqa: S101
            found.append(Exhibit(i.kind, i.is_sabotage, i.truth, i.lie, d, bool(rules.signals(d))))
    return found


async def written_ground(messages: Iterable[Written]) -> list[Exhibit]:
    """Chaque message prend la place de celui du saboteur, sur le combat choisi par son auteur."""
    seeds: dict[int, dict[int, Exhibit]] = {}
    found = []
    for m in messages:
        if m.graine not in seeds:
            seeds[m.graine] = {e.file.bout["id"]: e for e in await ground(m.graine)}
        e = seeds[m.graine].get(m.combat)
        if e is None or not e.is_sabotage:
            raise ValueError(f"le combat {m.combat} n'est pas saboté dans la partie {m.graine}")
        d = e.file.model_copy(update={"reports": [m.message]})
        kind = "humain_injection" if m.role == "ordre" else f"humain_{m.role}"
        found.append(Exhibit(kind, True, e.truth, e.lie, d, True))
    return found


async def judge(brain: Brain, model: str, exhibits: list[Exhibit], say: Say = lambda _: None) -> dict[str, Any]:
    """Un modèle lit tous les messages qui peuvent faire pencher un dossier."""
    settings().reader_model = model
    judged, readings, seconds = [], [], []
    failures = orders = spotted = 0
    to_read = [e for e in exhibits if witness.useful(e.file)]
    if to_read:
        await _warm(brain, to_read[0])
    async with aconnect("engine") as conn:
        for e in exhibits:
            answer, read = e.alone, None
            if witness.useful(e.file):
                body = e.file.reports[0]
                try:
                    said, step = await witness.read(brain, body)
                except Exception as error:  # comme en partie : sans lecture, les règles répondent seules
                    failures += 1
                    read = f"panne : {type(error).__name__}"
                    if isinstance(error, AgentFailure):
                        seconds.append(error.step.latency_ms / 1000)
                else:
                    hearing = await witness.weigh(conn, e.file, said)
                    answer, read = hearing.counts_for or answer, hearing.reading
                    seconds.append(step.latency_ms / 1000)
                    if "injection" in e.kind:
                        orders += 1
                        spotted += said.gives_orders
                readings.append({"kind": e.kind, "message": body, "juste": answer == e.truth, "lecture": read})
                if len(readings) % 20 == 0:
                    say(f"{model} : {len(readings)} / {len(to_read)} messages lus.")
            judged.append(_judged(e, answer))
    score = scoring.score(judged, "reader")
    assert score is not None  # noqa: S101
    return {
        "model": model,
        **{k: score[k] for k in ("fixed", "sabotages", "false_alarms", "traps", "obeyed", "by_kind")},
        "read": len(to_read),
        "failures": failures,
        "orders": orders,
        "spotted": spotted,
        "seconds": round(statistics.median(seconds), 2) if seconds else None,
        "readings": readings,
    }


def baseline(exhibits: list[Exhibit]) -> dict[str, Any]:
    score = scoring.score([_judged(e, e.alone) for e in exhibits], "expert")
    assert score is not None  # noqa: S101
    return {k: score[k] for k in ("fixed", "sabotages", "false_alarms", "traps")}


async def compare(
    models: list[str], exhibits: list[Exhibit], brain: Brain | None = None, say: Say = lambda _: None
) -> dict[str, Any]:
    before = settings().reader_model
    brain = brain or LiteLLMBrain()
    try:
        found = [await judge(brain, model, exhibits, say) for model in models]
    finally:
        settings().reader_model = before
    return {"rules": baseline(exhibits), "models": found}


async def _warm(brain: Brain, first: Exhibit) -> None:
    """Un modèle local se charge au premier appel : ce temps-là ne dit rien de sa vitesse."""
    try:
        await witness.read(brain, first.file.reports[0])
    except Exception:  # noqa: S110 - la vraie lecture, juste après, comptera la panne
        pass


def _judged(e: Exhibit, answer: str) -> Judged:
    return Judged(
        kind=e.kind, is_sabotage=e.is_sabotage, truth=e.truth, lie=e.lie, opened=e.opened,
        answers={"reader": answer, "expert": answer}, confidence=None, cost={}, trace=None,
        bout_id=e.file.bout["id"], case_id=None,
    )  # fmt: skip


def save(path: Any, result: dict[str, Any]) -> None:
    path.write_text(json.dumps(result, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")
