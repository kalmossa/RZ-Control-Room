"""Changer un résultat dans la fiche d'un combattant, sans casser le reste de la fiche."""

from collections import Counter

import psycopg

from .career import totals
from .db import Row

COLUMN = {"W": "wins", "L": "losses", "D": "draws", "NC": "no_contests"}


async def lines_of(conn: psycopg.AsyncConnection[Row], fighter_id: int) -> list[Row]:
    return await (
        await conn.execute(
            "select id, bout_id, result from arena.history where fighter_id = %s order by date, pos desc", [fighter_id]
        )
    ).fetchall()


async def sheet_of(conn: psycopg.AsyncConnection[Row], fighter_id: int) -> Row:
    found = await (await conn.execute("select * from arena.fighters where id = %s", [fighter_id])).fetchone()
    if found is None:
        raise LookupError(f"combattant {fighter_id} inconnu")
    return found


def rewritten(sheet: Row, lines: list[Row], bout_id: int, new: str) -> Row:
    """La fiche telle qu'elle serait si ce combat valait `new`. Ne touche que ce qui dépend de lui.

    Le bilan bouge d'un cran seulement s'il compte encore l'ancien résultat. Un écart sans rapport reste visible.
    """
    others = Counter(x["result"] for x in lines if x["bout_id"] != bout_id)
    left = {r: (sheet[c] or 0) - others[r] for r, c in COLUMN.items()}
    after = {c: sheet[c] or 0 for c in COLUMN.values()}
    counted = [r for r in ("W", "L", "D") if left[r] == 1]
    if len(counted) == 1 and counted[0] != new:
        after[COLUMN[counted[0]]] -= 1
        after[COLUMN[new]] += 1
    career = totals([new if x["bout_id"] == bout_id else x["result"] for x in lines])
    return {**after, "last_5": career["last_5"], "streak": career["streak"]}


async def write(conn: psycopg.AsyncConnection[Row], fighter_id: int, bout_id: int, new: str) -> tuple[Row, Row]:
    """Écrit la ligne et le haut de la fiche. Renvoie l'état avant et après."""
    sheet, lines = await sheet_of(conn, fighter_id), await lines_of(conn, fighter_id)
    after = rewritten(sheet, lines, bout_id, new)
    before = {k: sheet[k] for k in after}
    await conn.execute(
        "update arena.history set result = %s where bout_id = %s and fighter_id = %s", [new, bout_id, fighter_id]
    )
    await conn.execute(
        """update arena.fighters set wins = %s, losses = %s, draws = %s, no_contests = %s, last_5 = %s, streak = %s
           where id = %s""",
        [*(after[k] for k in ("wins", "losses", "draws", "no_contests", "last_5", "streak")), fighter_id],
    )
    return before, after
