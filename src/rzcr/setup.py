"""Première installation : secrets aléatoires, schémas, rôles."""

import secrets

from psycopg import sql

from .config import ROOT, settings
from .db import connect, run_sql_file

SECRETS = (
    "POSTGRES_PASSWORD AGENT_RO_PASSWORD SABOTEUR_PASSWORD CORRECTOR_PASSWORD WEB_RO_PASSWORD API_KEY MASK_SECRET"
).split()


def write_env() -> list[str]:
    """Complète `.env` sans jamais remplacer une valeur existante."""
    path = ROOT / ".env"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    present = {line.split("=", 1)[0] for line in text.splitlines() if "=" in line}
    added = [name for name in SECRETS if name not in present]
    if not added:
        return []
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(f"{name}={secrets.token_hex(20)}\n" for name in added)
    path.write_text(text, encoding="utf-8")
    settings.cache_clear()
    return added


def prepare_arena() -> None:
    with connect() as conn:
        run_sql_file(conn, "020_arena.sql")
        run_sql_file(conn, "030_roles.sql")
        for role in ("agent_ro", "saboteur", "corrector", "web_ro"):
            password = sql.Literal(getattr(settings(), f"{role}_password"))
            conn.execute(sql.SQL("alter role {} password {}").format(sql.Identifier(role), password))
