"""Ce que les personnes ont déjà décidé sur des dossiers qui se ressemblent.

Pas de modèle d'embedding : la ressemblance qui compte est celle des preuves, pas celle des mots. Chaque dossier est
un vecteur de 36 cases, une par couple source et vote, et pgvector rend les plus proches. Deux dossiers miroirs (coin
rouge et coin bleu échangés) ont le même vecteur.
"""

from typing import Any

import psycopg

from .db import Row
from .dossier import OUTCOMES, SOURCES

_SWAP = {"fighter1": "fighter2", "fighter2": "fighter1"}
_MIRROR = {"line1": "line2", "line2": "line1", "totals1": "totals2", "totals2": "totals1", "seen1": "seen2",
           "seen2": "seen1"}  # fmt: skip
NEAR = 2.01  # deux sources d'écart au plus : chaque source différente ajoute 2 au carré de la distance


def mirrored(votes: dict[str, str | None]) -> bool:
    """On regarde toujours le combat du côté de celui que la carte donne gagnant."""
    return next((v for s in SOURCES if (v := votes[s]) in _SWAP), None) == "fighter2"


def turn(answer: str | None, mirror: bool) -> str | None:
    return _SWAP.get(answer or "", answer) if mirror else answer


def pattern(votes: dict[str, str | None], reported: bool) -> list[int]:
    mirror = mirrored(votes)
    cells: list[int] = []
    for source in SOURCES:
        vote = turn(votes[_MIRROR.get(source, source) if mirror else source], mirror)
        cells += [int(vote == o) for o in (*OUTCOMES, None)]
    return [*cells, int(reported)]


async def learn(
    conn: psycopg.AsyncConnection[Row], decision_id: int, case: Row, verdict: str, answer: str, reason: str
) -> None:
    votes = case["dossier"]["votes"]
    mirror = mirrored(votes)
    await conn.execute(
        """insert into memory.lessons (decision_id, bout_id, pattern, proposed, decided, answer, verdict, reason)
           values (%s, %s, %s::memory.vector, %s, %s, %s, %s, %s)""",
        [decision_id, case["bout_id"], str(pattern(votes, bool(case["dossier"]["reports"]))),
         turn(case["final"], mirror), turn(answer, mirror), answer, verdict, reason],
    )  # fmt: skip


async def recall(
    conn: psycopg.AsyncConnection[Row], bout_id: int, votes: dict[str, str | None], reported: bool
) -> list[dict[str, Any]]:
    """Les trois décisions les plus proches, sur d'autres combats : relire sa propre réponse serait tricher."""
    mirror, cells = mirrored(votes), str(pattern(votes, reported))
    found = await (
        await conn.execute(
            """select * from (
                 select decision_id, proposed, decided, reason,
                        pattern operator(memory.<->) %s::memory.vector as distance
                 from memory.lessons where bout_id <> %s) l
               where distance <= %s order by distance, decision_id desc limit 3""",
            [cells, bout_id, NEAR],
        )
    ).fetchall()
    return [
        {
            "same_evidence": x["distance"] < 0.01,
            "machine_said": turn(x["proposed"], mirror),
            "human_decided": turn(x["decided"], mirror),
            "human_reason": x["reason"],
        }
        for x in found
    ]
