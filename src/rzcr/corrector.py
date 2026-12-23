"""Le seul code qui répare la copie de travail, et seulement avec une décision humaine.

Les agents ne fournissent qu'un résultat. Les lignes à changer sont calculées ici : aucun SQL ne vient d'un modèle.
"""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

import psycopg
from pydantic import BaseModel, Field, model_validator

from . import dossier, memory, sheets
from .db import Row, aconnect

GENESIS = "0" * 64
Target = Literal["fighter1", "fighter2", "draw", "no_contest"]


class Ruling(BaseModel):
    """La décision d'une personne."""

    verdict: Literal["approve", "reject", "override"]
    reason: str = Field(min_length=3, max_length=1000)
    decided_by: str = Field(min_length=1, max_length=80)
    result: Target | None = None

    @model_validator(mode="after")
    def _override_needs_a_result(self) -> "Ruling":
        if (self.verdict == "override") != (self.result is not None):
            raise ValueError("`result` accompagne « override », et lui seul")
        return self


class Refused(RuntimeError):
    """La décision n'est pas applicable dans l'état actuel du dossier."""


async def preview(conn: psycopg.AsyncConnection[Row], bout_id: int, target: str) -> list[dict[str, Any]]:
    """L'effet domino : tout ce qui changera si `target` est retenu, sans rien écrire."""
    d = await dossier.load(conn, bout_id)
    if d is None:
        raise Refused(f"combat {bout_id} inconnu")
    changes: list[dict[str, Any]] = []
    if d.card != target:
        changes.append(
            {"place": "card", "field": "winner", "before": d.card, "after": target, "name": d.bout["event_name"]}
        )
    for side in (1, 2):
        fighter = d.bout[f"fighter{side}_id"]
        sheet, lines = await sheets.sheet_of(conn, fighter), await sheets.lines_of(conn, fighter)
        mine = next((x for x in lines if x["bout_id"] == bout_id), None)
        if mine is None:
            continue
        new = dossier.result_for(target, side)
        after = {"result": new, **sheets.rewritten(sheet, lines, bout_id, new)}
        before = {"result": mine["result"], **sheet}
        name = d.bout[f"fighter{side}_name"]
        changes += [
            {"place": f"sheet{side}", "field": k, "before": before[k], "after": v, "name": name}
            for k, v in after.items()
            if before[k] != v
        ]
    return changes


async def decide(case_id: UUID | str, ruling: Ruling) -> dict[str, Any]:
    """Enregistre la décision et répare, dans une seule transaction : pas de réparation sans trace, ni l'inverse."""
    async with aconnect("corrector") as conn:
        # Un verrou unique garde l'ordre de la chaîne d'empreintes.
        await conn.execute("select pg_advisory_xact_lock(hashtext('decisions'))")
        case = await (
            await conn.execute("select bout_id, status, final, dossier from control.cases where id = %s", [case_id])
        ).fetchone()
        if case is None:
            raise Refused("dossier inconnu")
        if case["status"] != "awaiting":
            raise Refused(f"ce dossier n'attend pas de décision (état : {case['status']})")

        target: str = ruling.result or case["final"]
        if ruling.verdict == "approve" and target not in dossier.OUTCOMES:
            raise Refused("rien à approuver : les agents n'ont pas conclu. Choisis un résultat ou refuse.")

        decision_id = await _record(conn, case_id, ruling)
        # Refuser, c'est dire que la carte avait raison.
        answer = case["dossier"]["votes"]["card"] if ruling.verdict == "reject" else target
        if answer:
            await memory.learn(conn, decision_id, case, ruling.verdict, answer, ruling.reason)
        changes: list[dict[str, Any]] = []
        if ruling.verdict != "reject":
            changes = await preview(conn, case["bout_id"], target)
            await _write(conn, case["bout_id"], target)
            await conn.execute(
                "insert into control.corrections (case_id, changes) values (%s, %s)",
                [case_id, json.dumps(changes, default=str)],
            )
        status = "rejected" if ruling.verdict == "reject" else "approved"
        await conn.execute("update control.cases set status = %s, updated_at = now() where id = %s", [status, case_id])
        await conn.commit()
    return {"status": status, "changes": changes}


async def _write(conn: psycopg.AsyncConnection[Row], bout_id: int, target: str) -> None:
    d = await dossier.load(conn, bout_id)
    assert d is not None  # noqa: S101 - déjà vérifié par preview
    winner = d.bout.get(f"{target}_id")  # draw et no_contest : pas de vainqueur
    await conn.execute("update arena.bouts set winner_id = %s where id = %s", [winner, bout_id])
    for side in (1, 2):
        if d.votes[f"line{side}"] is not None:
            await sheets.write(conn, d.bout[f"fighter{side}_id"], bout_id, dossier.result_for(target, side))


async def _record(conn: psycopg.AsyncConnection[Row], case_id: UUID | str, r: Ruling) -> int:
    last = await (await conn.execute("select hash from control.decisions order by id desc limit 1")).fetchone()
    previous = last["hash"] if last else GENESIS
    now = datetime.now(UTC)
    cursor = await conn.execute(
        """insert into control.decisions (case_id, verdict, result, reason, decided_by, created_at, prev_hash, hash)
           values (%s, %s, %s, %s, %s, %s, %s, %s) returning id""",
        [case_id, r.verdict, r.result, r.reason, r.decided_by, now, previous,
         fingerprint(previous, str(case_id), r.verdict, r.result, r.reason, r.decided_by, now)],
    )  # fmt: skip
    row = await cursor.fetchone()
    assert row is not None  # noqa: S101
    return row["id"]


def fingerprint(
    previous: str, case_id: str, verdict: str, result: str | None, reason: str, by: str, at: datetime
) -> str:
    # À la milliseconde : la précision que garde l'interface.
    stamp = at.astimezone(UTC).isoformat(timespec="milliseconds")
    body = json.dumps([previous, case_id, verdict, result, reason, by, stamp], ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


async def verify_journal() -> tuple[int, int | None]:
    """Relit toute la chaîne. Renvoie le nombre de décisions et l'id de la première qui ne colle pas."""
    async with aconnect("corrector") as conn:
        found = await (await conn.execute("select * from control.decisions order by id")).fetchall()
    previous = GENESIS
    for r in found:
        expected = fingerprint(
            previous, str(r["case_id"]), r["verdict"], r["result"], r["reason"], r["decided_by"], r["created_at"]
        )
        if r["prev_hash"] != previous or r["hash"] != expected:
            return len(found), r["id"]
        previous = r["hash"]
    return len(found), None
