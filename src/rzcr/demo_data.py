"""Jeu de données fictif : des carrières simulées, avec la même forme que la vraie base.

Il permet de lancer le projet et les tests sans aucune donnée de RoundZero.
"""

import math
import random
from datetime import date, timedelta

from . import masking
from .career import totals
from .db import connect, run_sql_file

COUNTRIES = ["France", "Brésil", "Pologne", "Japon", "Mexique", "Géorgie", "Suède", "Maroc", "Canada", "Irlande"]
CLASSES = ["Flyweight", "Bantamweight", "Featherweight", "Lightweight", "Welterweight", "Middleweight"]
METHODS = [
    ("KO/TKO", "Punches", "TKO (Punches) Round {r}"),
    ("KO/TKO", "Head Kick", "KO (Head Kick) Round {r}"),
    ("SUB", "Rear Naked Choke", "Submission (Rear Naked Choke) Round {r}"),
    ("SUB", "Armbar", "Submission (Armbar) Round {r}"),
    ("DEC", "Unanimous", "Decision (Unanimous)"),
    ("DEC", "Split", "Decision (Split)"),
]


def build(seed: int = 7, fighters: int = 1800, events: int = 700) -> dict[str, int]:
    rng = random.Random(seed)  # noqa: S311 - simulation, pas de sécurité
    secret = f"demo-{seed}"
    people = [
        {
            "id": i,
            "name": masking.fake_name(secret, f"fighter {i}"),
            "country": rng.choice(COUNTRIES),
            "cls": CLASSES[i % len(CLASSES)],
            "skill": rng.gauss(0, 1),
            "log": [],
        }
        for i in range(1, fighters + 1)
    ]
    by_class = {c: [p for p in people if p["cls"] == c] for c in CLASSES}
    event_rows, bout_rows = [], []
    day = date(2014, 1, 4)
    bout_id = 0
    for event_id in range(1, events + 1):
        day += timedelta(days=rng.choice([7, 7, 14]))
        event_rows.append((event_id, f"Gala {event_id}", day, rng.choice(COUNTRIES)))
        busy: set[int] = set()
        for _ in range(10):
            pool = by_class[rng.choice(CLASSES)]
            a = rng.choice(pool)
            met = [q for q in pool if q["id"] in {x["opponent"]["id"] for x in a["log"]}]
            b = rng.choice(met) if met and rng.random() < 0.12 else rng.choice(pool)
            if a is b or a["id"] in busy or b["id"] in busy:
                continue
            busy |= {a["id"], b["id"]}
            bout_id += 1
            method, detail, text = rng.choice(METHODS)
            rnd = 3 if method == "DEC" else rng.randint(1, 3)
            a_wins = rng.random() < 1 / (1 + math.exp(b["skill"] - a["skill"]))
            result, winner = ("W", a["id"]) if a_wins else ("L", b["id"])
            draw = rng.random()
            if draw < 0.02:
                result, winner, method, detail, text = "D", None, "DRAW", "Majority", "Draw (Majority)"
            elif draw < 0.05:
                result, winner, method, detail, text = "NC", None, "NC", "Overturned", "Overturned to No Contest"
            bout_rows.append(
                (bout_id, event_id, day, a["id"], b["id"], winner, method, detail, rnd, None, a["cls"], False)
            )
            records = {p["id"]: _record(p["log"]) for p in (a, b)}
            for me, other, mine in ((a, b, result), (b, a, {"W": "L", "L": "W"}.get(result, result))):
                me["log"].append(
                    {
                        "opponent": other,
                        "bout": bout_id,
                        "event": f"Gala {event_id}",
                        "date": day,
                        "result": mine,
                        "text": text.format(r=rnd),
                        "record": records[other["id"]],
                    }
                )

    with connect() as conn:
        run_sql_file(conn, "010_schema.sql")
        cur = conn.cursor()
        with cur.copy("copy rz.events from stdin") as copy:
            for row in event_rows:
                copy.write_row(row)
        with cur.copy("copy rz.fighters from stdin") as copy:
            for p in people:
                t = totals([x["result"] for x in p["log"]])
                last = p["log"][-1]["date"] if p["log"] else None
                copy.write_row((p["id"], p["name"], "M", p["country"], p["cls"], *t.values(), last))
        with cur.copy("copy rz.bouts from stdin") as copy:
            for row in bout_rows:
                copy.write_row(row)
        line = 0
        with cur.copy("copy rz.history from stdin") as copy:
            for p in people:
                for pos, x in enumerate(reversed(p["log"]), 1):
                    line += 1
                    copy.write_row(
                        (line, p["id"], pos, x["bout"], x["opponent"]["id"], x["opponent"]["name"], x["event"],
                         x["date"], x["result"], x["text"], x["record"])
                    )  # fmt: skip
    return {"fighters": len(people), "events": len(event_rows), "bouts": len(bout_rows), "history": line}


def slip(n: int = 6) -> int:
    """Glisse quelques cartes fausses dans la référence : de quoi surveiller, même sans partie."""
    with connect() as conn:
        return conn.execute(
            """update rz.bouts set winner_id = case winner_id when fighter1_id then fighter2_id else fighter1_id end
               where id in (select id from rz.bouts where winner_id is not null order by md5(id::text) limit %s)""",
            [n],
        ).rowcount


def _record(log: list[dict]) -> str:
    t = totals([x["result"] for x in log])
    return f"{t['wins']}-{t['losses']}" + (f"-{t['draws']}" if t["draws"] else "")
