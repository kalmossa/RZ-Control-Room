"""La démo en ligne : une vraie partie, enregistrée puis servie en pages fixes.

    uv run python web/demo/demo.py enregistrer   # garde la dernière partie dans web/demo/partie.json
    uv run python web/demo/demo.py exporter      # écrit le site dans web/demo/site, prêt pour GitHub Pages
    uv run python web/demo/demo.py publier       # exporte, puis envoie le site sur la branche gh-pages

Le site est construit deux fois : en français à la racine, en anglais sous /en. Les agents ont répondu en français.
Leurs textes sont traduits dans web/demo/anglais.json, et l'export s'arrête s'il en manque un.

L'enregistrement demande la base et une interface construite. L'export n'a besoin que du fichier : ni base, ni modèle.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx

WEB = Path(__file__).resolve().parents[1]
TAPE = WEB / "demo" / "partie.json"
SITE = WEB / "demo" / "site"
ENGLISH = WEB / "demo" / "anglais.json"
BASE = "/RZ-Control-Room"
PORT = 5182
# L'interface refuse de démarrer sans ses secrets. La démo n'a ni base ni API : ces valeurs ne servent à rien d'autre.
NO_SECRET = {"WEB_RO_PASSWORD": "demo", "API_KEY": "demo"}


@contextmanager
def serve(command: list[str], url: str, env: dict[str, str]) -> Iterator[None]:
    program = subprocess.Popen(command, cwd=WEB, env={**os.environ, **env}, stdout=subprocess.DEVNULL)  # noqa: S603
    try:
        for _ in range(80):
            try:
                httpx.get(url, timeout=5)
                break
            except httpx.TransportError:
                time.sleep(0.25)
        else:
            raise SystemExit(f"aucune réponse de {url}")
        yield
    finally:
        program.terminate()


def web(replay: str, **env: str):
    address = f"http://127.0.0.1:{PORT}"
    settings: dict[str, str] = {
        "HOST": "127.0.0.1",
        "PORT": str(PORT),
        "ORIGIN": address,
        "REPLAY": replay,
        "REPLAY_FILE": str(TAPE),
    }
    return serve(["node", "build"], address, {**settings, **env})


def build(base: str = "", lang: str = "fr") -> None:
    env = {**NO_SECRET, **os.environ, "BASE_PATH": base, "DEMO_LANG": lang}
    subprocess.run("npm run build", cwd=WEB, env=env, shell=True, check=True)  # noqa: S602, S607


def record() -> None:
    from rzcr.config import settings
    from rzcr.db import connect, rows

    build()
    TAPE.unlink(missing_ok=True)
    api = [sys.executable, "-m", "rzcr", "api", "--port", "4202"]
    with (
        serve(api, "http://127.0.0.1:4202/health", {}),
        web("ecrire", API_URL="http://127.0.0.1:4202", DB_NAME=settings().db_name, LANGFUSE_PUBLIC_KEY=""),
        httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=60) as client,
    ):
        for path in ("/cases", "/scores", "/journal"):
            client.get(path).raise_for_status()
        cases = json.loads(TAPE.read_text(encoding="utf-8"))["dossiers"]["cases"]
        for case in cases:
            client.get(f"/cases/{case['id']}").raise_for_status()

    tape = json.loads(TAPE.read_text(encoding="utf-8"))
    # Dans l'application, le corrigé reste caché tant qu'une personne n'a pas décidé. La démo l'emporte avec elle : le
    # visiteur le découvre après avoir répondu. On n'y montre que cette partie.
    with connect() as conn:
        for item in rows(
            conn,
            """select c.id::text, i.kind, i.truth, c.answers from control.cases c join control.runs r on r.id = c.run_id
               join secret.items i on i.run_id = r.game_id and i.bout_id = c.bout_id where c.id = any(%s::uuid[])""",
            [case["id"] for case in cases],
        ):
            tape[item["id"]]["reveal"] = {k: item[k] for k in ("kind", "truth", "answers")}
    shown = tape["scores"]["run"]["id"]
    if shown != tape["dossiers"]["run"]["id"]:
        raise SystemExit("la dernière partie notée n'est pas le dernier passage : rejoue une partie avant")
    tape["scores"]["runs"] = [r for r in tape["scores"]["runs"] if r["id"] == shown]
    tape["scores"]["rounds"] = [r for r in tape["scores"]["rounds"] if r["id"] == shown]
    known = {case["id"] for case in cases}
    tape["journal"]["decisions"] = [d for d in tape["journal"]["decisions"] if d["caseId"] in known]
    TAPE.write_text(json.dumps(tape, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")
    print(f"{len(cases)} dossiers gardés, {TAPE.stat().st_size // 1024} Ko.")


def translate() -> str:
    """La partie en anglais. Les messages des visiteurs déjà écrits dans une autre langue restent tels quels."""
    known = json.loads(ENGLISH.read_text(encoding="utf-8"))
    missing = set[str]()

    def walk(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, str) and value not in known and re.search(r"\b(le|la|les|une|est|dans|que)\b", value):
            missing.add(value)
        return known.get(value, value) if isinstance(value, str) else value

    tape = walk(json.loads(TAPE.read_text(encoding="utf-8")))
    if missing := {m for m in missing if not m.startswith("El resultado")}:
        raise SystemExit(f"{len(missing)} textes sans traduction dans {ENGLISH.name}, dont : {sorted(missing)[0]}")
    return json.dumps(tape, ensure_ascii=False)


def export() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    pages = write_site(BASE, SITE, "fr", TAPE)
    with tempfile.TemporaryDirectory() as folder:
        tape = Path(folder) / "partie.json"
        tape.write_text(translate(), encoding="utf-8")
        pages += write_site(f"{BASE}/en", SITE / "en", "en", tape)
    check_links()
    print(f"{pages} pages dans {SITE}")


def write_site(base: str, site: Path, lang: str, tape: Path) -> int:
    build(base, lang)
    shutil.copytree(WEB / "build" / "client" / base.strip("/"), site, ignore=shutil.ignore_patterns("*.br", "*.gz"))
    cases = [c["id"] for c in json.loads(TAPE.read_text(encoding="utf-8"))["dossiers"]["cases"]]
    pages = ["/", "/defi", "/piege", "/cases", "/scores", "/journal", *(f"/cases/{i}" for i in cases)]
    with (
        web("lire", **NO_SECRET, REPLAY_FILE=str(tape)),
        httpx.Client(base_url=f"http://127.0.0.1:{PORT}{base}", timeout=60) as client,
    ):
        for page in pages:
            html = client.get(page).raise_for_status().text
            data = client.get(f"{page.rstrip('/')}/__data.json").raise_for_status().content
            folder = site / page.strip("/")
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "__data.json").write_bytes(data)
            # /cases et /cases/ mènent au même endroit, que l'hébergeur ajoute la barre ou non.
            (folder / "index.html").write_text(html, encoding="utf-8")
            if folder != site:
                folder.with_suffix(".html").write_text(html, encoding="utf-8")
        (site / "404.html").write_text(client.get("/introuvable").text, encoding="utf-8")
    return len(pages)


def check_links() -> None:
    broken = {
        link
        for page in SITE.rglob("*.html")
        for link in re.findall(rf'(?:href|src)="{BASE}(/[^"#?]*)"', page.read_text(encoding="utf-8"))
        if not any((SITE / (link.strip("/") + end).strip("/")).is_file() for end in ("", ".html", "/index.html"))
    }
    if broken:
        raise SystemExit(f"liens cassés : {sorted(broken)[:5]}")


def publish() -> None:
    """La branche gh-pages ne contient que le site, en un seul commit : son historique n'a aucun intérêt."""
    export()
    (SITE / ".nojekyll").touch()  # sinon GitHub ignore le dossier _app

    def git(*args: str, **options: str) -> str:
        done = subprocess.run(["git", *args], cwd=WEB, env={**os.environ, **options}, check=True, capture_output=True)  # noqa: S603, S607
        return done.stdout.decode().strip()

    with tempfile.TemporaryDirectory() as folder:
        index = {"GIT_INDEX_FILE": str(Path(folder) / "index")}  # l'index du dépôt n'est pas touché
        git("--work-tree", str(SITE), "add", "--all", "--force", ".", **index)
        tree = git("write-tree", **index)
    commit = git("commit-tree", tree, "-m", f"Démo construite depuis {git('rev-parse', '--short', 'HEAD')}")
    git("push", "--force", "origin", f"{commit}:refs/heads/gh-pages")
    print("Envoyé : https://kalmossa.github.io/RZ-Control-Room/")


if __name__ == "__main__":
    {"enregistrer": record, "exporter": export, "publier": publish}[sys.argv[1]]()
