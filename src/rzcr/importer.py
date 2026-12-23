"""Remplit la copie de référence `rz` depuis une sauvegarde de RoundZero, en l'anonymisant."""

import re
import subprocess
from pathlib import Path

import psycopg
from psycopg import sql

from . import masking
from .config import ROOT, settings
from .db import Row, connect, rows, run_sql_file

TABLES = ("fighters", "events", "event_fights")


def restore_dump(dump: Path) -> None:
    """Charge trois tables sportives dans `public`. Les comptes et les paiements restent dans la sauvegarde."""
    with connect() as conn:
        drop_staging(conn)
    command = ["docker", "compose", "exec", "-T", "postgres", "pg_restore", "--no-owner", "--no-acl"]
    command += [arg for table in TABLES for arg in ("-t", table)]
    with dump.open("rb") as source:
        subprocess.run([*command, "-U", "owner", "-d", settings().db_name], stdin=source, cwd=ROOT, check=True)  # noqa: S603


def drop_staging(conn: psycopg.Connection[Row]) -> None:
    for table in TABLES:
        conn.execute(sql.SQL("drop table if exists public.{}").format(sql.Identifier(table)))


def import_staging() -> dict[str, int]:
    secret = settings().mask_secret
    shift = masking.date_shift(secret)
    with connect() as conn:
        run_sql_file(conn, "010_schema.sql")
        conn.execute(
            """create temp table raw_history as
               select row_number() over (order by f.id, h.pos)::int as id, f.id as fighter_id, h.pos::int as pos,
                      h.row->>'opponent' as opponent, h.row->>'event' as event,
                      case when h.row->>'event_date' ~ '^\\d{4}-\\d{2}-\\d{2}$' then (h.row->>'event_date')::date end
                        as date,
                      h.row->>'result' as result, h.row->>'date' as method_text,
                      h.row->>'opponent_record' as opponent_record
               from public.fighters f
               cross join lateral jsonb_array_elements(
                 case when f.fight_history is json object then (f.fight_history::jsonb)->'fights' else '[]'::jsonb end
               ) with ordinality as h(row, pos)"""
        )
        conn.execute("create temp table masked (kind text, real text, fake text, primary key (kind, real))")
        names = rows(
            conn,
            """select distinct name::text as n from public.fighters
               union select distinct opponent from raw_history where opponent is not null""",
        )
        events = rows(conn, "select distinct event as n from raw_history where event is not null")
        with conn.cursor().copy("copy masked (kind, real, fake) from stdin") as copy:
            for r in names:
                copy.write_row(("name", r["n"], masking.fake_name(secret, r["n"])))
            for r in events:
                copy.write_row(("event", r["n"], masking.fake_event(secret, r["n"])))
        conn.execute("analyze masked")

        conn.execute(
            """insert into rz.fighters
               select f.id, m.fake, f.gender, f.nationality, f.weight_class_current, f.record_total_wins,
                      f.record_total_losses, f.record_total_draws, f.record_total_nc, f.last_5_results,
                      f.current_streak, f.last_fight_date + %s
               from public.fighters f join masked m on m.kind = 'name' and m.real = f.name""",
            [shift],
        )
        conn.execute(
            "insert into rz.events select id, 'Gala ' || id, date + %s, country from public.events",
            [shift],
        )
        conn.execute(
            """insert into rz.bouts
               select b.id, b.event_id, coalesce(b.event_date, e.date) + %s, b.fighter1_id, b.fighter2_id, b.winner_id,
                      b.method, b.method_detail, b.round_num, b.time_str, b.weight_class,
                      coalesce(b.is_title_fight, false)
               from public.event_fights b
               join public.events e on e.id = b.event_id
               join rz.fighters f1 on f1.id = b.fighter1_id
               join rz.fighters f2 on f2.id = b.fighter2_id
               where b.status = 'completed'""",
            [shift],
        )
        conn.execute(
            """insert into rz.history (id, fighter_id, pos, opponent_name, event_name, date, result, method_text,
                                      opponent_record)
               select h.id, h.fighter_id, h.pos, n.fake, e.fake, h.date + %s, h.result, h.method_text, h.opponent_record
               from raw_history h
               left join masked n on n.kind = 'name' and n.real = h.opponent
               left join masked e on e.kind = 'event' and e.real = h.event""",
            [shift],
        )
        link_history(conn)
        _hide_names_in_text(conn)
        drop_staging(conn)
    return counts()


def link_history(conn: psycopg.Connection[Row]) -> None:
    """Relie une ligne de fiche à la carte : même combattant, même jour, et un seul combat ce jour-là."""
    conn.execute("create index if not exists bouts_f1 on rz.bouts (fighter1_id, date)")
    conn.execute("create index if not exists bouts_f2 on rz.bouts (fighter2_id, date)")
    conn.execute("analyze rz.bouts")
    conn.execute("analyze rz.history")
    conn.execute(
        """with side as (
             select id as bout_id, event_id, date, fighter1_id as fighter_id, fighter2_id as opponent_id from rz.bouts
             union all
             select id, event_id, date, fighter2_id, fighter1_id from rz.bouts
           ), one_bout as (
             select fighter_id, date, min(bout_id) as bout_id, min(event_id) as event_id,
                    min(opponent_id) as opponent_id
             from side group by fighter_id, date having count(*) = 1
           ), one_line as (
             select fighter_id, date, min(id) as id from rz.history where date is not null
             group by fighter_id, date having count(*) = 1
           )
           update rz.history h
           set bout_id = b.bout_id, opponent_id = b.opponent_id, event_name = 'Gala ' || b.event_id
           from one_line l join one_bout b using (fighter_id, date) where h.id = l.id"""
    )


def _hide_names_in_text(conn: psycopg.Connection[Row]) -> None:
    """Le détail d'une décision peut citer des juges : on ne garde que le vocabulaire des méthodes."""
    safe = re.compile(r"^[A-Za-z0-9 ()/,.&'\-]{0,80}$")
    for table, column in (("bouts", "method_detail"), ("history", "method_text")):
        query = sql.SQL("select distinct {c} as t from rz.{t} where {c} is not null").format(
            c=sql.Identifier(column), t=sql.Identifier(table)
        )
        bad = [r["t"] for r in conn.execute(query).fetchall() if not safe.match(r["t"]) or ":" in r["t"]]
        conn.execute(
            sql.SQL("update rz.{t} set {c} = null where {c} = any(%s)").format(
                c=sql.Identifier(column), t=sql.Identifier(table)
            ),
            [bad],
        )


def counts() -> dict[str, int]:
    with connect() as conn:
        found = rows(
            conn,
            """select (select count(*) from rz.fighters) as fighters, (select count(*) from rz.events) as events,
                      (select count(*) from rz.bouts) as bouts, (select count(*) from rz.history) as history,
                      (select count(*) from rz.history where bout_id is not null) as linked""",
        )
    return found[0]
