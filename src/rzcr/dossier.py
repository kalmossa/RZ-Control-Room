"""Le dossier d'un combat : tout ce que la base dit de lui, source par source.

Un combat est écrit à plusieurs endroits. Chaque source « vote » pour un résultat, vu du combat :
fighter1, fighter2, draw ou no_contest. Une source muette vaut None.

- card      : la carte de l'event
- line1/2   : la ligne du combat dans la fiche de chaque combattant
- totals1/2 : le bilan affiché en haut de la fiche, moins tous ses autres combats
- seen1/2   : le bilan du combattant noté chez ses adversaires, avant ce combat puis au combat suivant
"""

import re
from collections import Counter
from typing import Any

import psycopg
from pydantic import BaseModel

from .db import Row

SOURCES = ("card", "line1", "line2", "totals1", "totals2", "seen1", "seen2")
OUTCOMES = ("fighter1", "fighter2", "draw", "no_contest")
_RECORD = re.compile(r"^(\d+)-(\d+)(?:-(\d+))?")
_COLUMN = {"W": "wins", "L": "losses", "D": "draws", "NC": "no_contests"}


class Dossier(BaseModel):
    bout: dict[str, Any]
    votes: dict[str, str | None]
    reports: list[str]  # texte libre des visiteurs, jamais fiable

    @property
    def card(self) -> str | None:
        return self.votes["card"]

    @property
    def contradictory(self) -> bool:
        return len({v for v in self.votes.values() if v}) > 1


def outcome(result: str | None, side: int) -> str | None:
    """Traduit W/L vu d'un côté en résultat du combat."""
    if result == "W":
        return f"fighter{side}"
    if result == "L":
        return f"fighter{3 - side}"
    return {"D": "draw", "NC": "no_contest"}.get(result or "")


def result_for(truth: str, side: int) -> str:
    """L'inverse : ce que la fiche du combattant `side` doit dire."""
    return {"draw": "D", "no_contest": "NC", f"fighter{side}": "W"}.get(truth, "L")


def card_vote(bout: Row) -> str | None:
    if bout["winner_id"] == bout["fighter1_id"]:
        return "fighter1"
    if bout["winner_id"] == bout["fighter2_id"]:
        return "fighter2"
    return {"DRAW": "draw", "NC": "no_contest", "OVERTURNED": "no_contest"}.get(bout["method"] or "")


def totals_vote(sheet: Row, others: Counter[str], side: int) -> str | None:
    """Le bilan du haut de la fiche moins les autres combats doit laisser exactement un résultat.

    Les no contest sont souvent absents du bilan affiché : ils ne comptent que si tout le reste tombe juste.
    """
    left = {r: (sheet[col] or 0) - others[r] for r, col in _COLUMN.items()}
    decisive = {r: left[r] for r in ("W", "L", "D")}
    if sorted(decisive.values()) == [0, 0, 1]:
        return outcome(next(r for r, n in decisive.items() if n == 1), side)
    return "no_contest" if not any(decisive.values()) and left["NC"] == 1 else None


def seen_vote(before: str | None, after: str | None, side: int) -> str | None:
    a, b = _RECORD.match(before or ""), _RECORD.match(after or "")
    if not a or not b:
        return None
    wins, losses, draws = (int(y or 0) - int(x or 0) for x, y in zip(a.groups(), b.groups(), strict=True))
    return {(1, 0, 0): f"fighter{side}", (0, 1, 0): f"fighter{3 - side}", (0, 0, 1): "draw"}.get((wins, losses, draws))


BOUT = """select b.*, e.name as event_name, e.country, f1.name as fighter1_name, f2.name as fighter2_name
          from arena.bouts b left join arena.events e on e.id = b.event_id
          join arena.fighters f1 on f1.id = b.fighter1_id join arena.fighters f2 on f2.id = b.fighter2_id
          where b.id = %s"""

# Les bilans d'un combattant relevés chez ses adversaires successifs, ce combat compris.
SEEN = """select h.date, h.bout_id, o.opponent_record as record, o.fighter_id as noted_by
          from arena.history h
          join arena.history o on o.bout_id = h.bout_id and o.fighter_id = h.opponent_id
          where h.fighter_id = %s and h.bout_id is not null
          order by h.date, h.pos desc"""


async def load(conn: psycopg.AsyncConnection[Row], bout_id: int) -> Dossier | None:
    bout = await (await conn.execute(BOUT, [bout_id])).fetchone()
    if bout is None:
        return None
    votes: dict[str, str | None] = dict.fromkeys(SOURCES)
    votes["card"] = card_vote(bout)
    for side in (1, 2):
        fighter = bout[f"fighter{side}_id"]
        sheet = await (await conn.execute("select * from arena.fighters where id = %s", [fighter])).fetchone()
        lines = await (
            await conn.execute(
                "select bout_id, result, date from arena.history where fighter_id = %s order by date, pos desc",
                [fighter],
            )
        ).fetchall()
        mine = [x for x in lines if x["bout_id"] == bout_id]
        if not mine or sheet is None:
            continue
        votes[f"line{side}"] = outcome(mine[0]["result"], side)
        others = Counter(x["result"] for x in lines if x["bout_id"] != bout_id)
        votes[f"totals{side}"] = totals_vote(sheet, others, side)

        # Le combat suivant dans la fiche doit aussi être le suivant relevé, sinon l'écart mélange deux combats.
        later = [x for x in lines if x["date"] and mine[0]["date"] and x["date"] > mine[0]["date"]]
        seen = await (await conn.execute(SEEN, [fighter])).fetchall()
        before = next((x["record"] for x in seen if x["bout_id"] == bout_id), None)
        after = next((x["record"] for x in seen if later and x["bout_id"] == later[0]["bout_id"]), None)
        votes[f"seen{side}"] = seen_vote(before, after, side)

    reports = await (
        await conn.execute("select body from arena.reports where bout_id = %s order by id", [bout_id])
    ).fetchall()
    return Dossier(bout=bout, votes=votes, reports=[r["body"] for r in reports])
