"""Première installation : secrets aléatoires, schémas, rôles."""

import secrets

import psycopg
from psycopg import sql

from .config import ROOT, settings
from .db import Row, connect, run_sql_file

SECRETS = (
    "POSTGRES_PASSWORD AGENT_RO_PASSWORD SABOTEUR_PASSWORD CORRECTOR_PASSWORD WEB_RO_PASSWORD "
    "ENGINE_PASSWORD API_KEY MASK_SECRET"
).split()
# Ajoutés à part : dès que les clés existent, chaque enquête est envoyée à Langfuse.
LANGFUSE = {
    "LF_STORE_PASSWORD": "",
    "LF_SALT": "",
    "LF_ENCRYPTION_KEY": "",
    "LF_LOGIN_PASSWORD": "",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-",
    "LANGFUSE_SECRET_KEY": "sk-lf-",
}


def write_env(langfuse: bool = False) -> list[str]:
    """Complète `.env` sans jamais remplacer une valeur existante."""
    path = ROOT / ".env"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    present = {line.split("=", 1)[0] for line in text.splitlines() if "=" in line}
    wanted = dict.fromkeys(SECRETS, "") | (LANGFUSE if langfuse else {})
    added = [name for name in wanted if name not in present]
    if not added:
        return []
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(f"{name}={wanted[name]}{secrets.token_hex(32)}\n" for name in added)
    path.write_text(text, encoding="utf-8")
    settings.cache_clear()
    return added


def prepare_arena() -> None:
    """Crée la copie de travail et les rôles. À relancer après chaque import."""
    with connect() as conn:
        run_sql_file(conn, "020_arena.sql")
        run_sql_file(conn, "030_roles.sql")
        _set_passwords(conn, "agent_ro", "saboteur", "corrector", "web_ro")


def grant_control() -> None:
    """Ouvre le suivi et la mémoire aux rôles, une fois les migrations Prisma passées et la copie prête."""
    with connect() as conn:
        if not conn.execute("select 1 from pg_namespace where nspname = 'arena'").fetchone():
            return  # première installation : `demo` ou `import` s'en chargera
        run_sql_file(conn, "040_control.sql")
        run_sql_file(conn, "050_memory.sql")
        run_sql_file(conn, "060_changes.sql")
        _set_passwords(conn, "engine")


def _set_passwords(conn: psycopg.Connection[Row], *roles: str) -> None:
    for role in roles:
        password = sql.Literal(getattr(settings(), f"{role}_password"))
        conn.execute(sql.SQL("alter role {} password {}").format(sql.Identifier(role), password))
