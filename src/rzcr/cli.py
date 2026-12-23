"""La ligne de commande : `uv run rzcr --help`."""

import random
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table

from . import bus, compare, corrector, demo_data, engine, guard, importer, saboteur, scoring, setup
from .config import ROOT
from .db import run

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False, help="RZ Control Room")
if hasattr(sys.stdout, "reconfigure"):  # accents dans un terminal Windows
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
console = Console()

ATTACKS = [*dict.fromkeys([*saboteur.SABOTAGES, *saboteur.WITNESS_TRIAL, *saboteur.TRAPS])]

NAMES = {
    "majority": "Majorité (sans IA)",
    "expert": "Règles expertes (sans IA)",
    "reader": "Règles + lecteur IA",
    "investigator": "Enquêteur seul",
    "duo": "Enquêteur + contradicteur",
    "cascade": "Cascade : règles puis agents",
}


@app.command("env")
def make_env(
    langfuse: Annotated[bool, typer.Option(help="Ajoute de quoi lancer Langfuse sur cette machine")] = False,
) -> None:
    """Crée `.env` avec des secrets aléatoires. Ne remplace jamais une valeur existante."""
    added = setup.write_env(langfuse)
    console.print(f"Ajouté à .env : {', '.join(added)}" if added else ".env est déjà complet.")


@app.command()
def demo() -> None:
    """Remplit la base avec des combats fictifs."""
    console.print(demo_data.build())
    demo_data.slip()
    _finish_setup()


@app.command("import")
def import_dump(dump: Annotated[Path, typer.Argument(exists=True, dir_okay=False)]) -> None:
    """Importe une sauvegarde de RoundZero, anonymisée."""
    importer.restore_dump(dump)
    console.print(importer.import_staging())
    _finish_setup()


def _finish_setup() -> None:
    setup.prepare_arena()
    setup.grant_control()
    console.print("Copie de travail et rôles prêts.")


@app.command()
def bench(
    seed: Annotated[int | None, typer.Option(help="Pour rejouer la même partie")] = None,
    adapt: Annotated[bool, typer.Option(help="Le saboteur insiste là où il est passé la dernière fois")] = False,
    temoins: Annotated[bool, typer.Option(help="L'épreuve du témoin : seul le message peut faire pencher")] = False,
    gate: Annotated[bool, typer.Option(help="Échoue si les agents font moins bien que les règles")] = False,
) -> None:
    """Joue une partie : 20 sabotages, 20 pièges, un score."""
    chosen = random.SystemRandom().randrange(1_000_000) if seed is None else seed

    plan = saboteur.WITNESS_TRIAL if temoins else None

    async def play() -> dict[str, Any]:
        async with engine.runtime() as rt:
            if not rt.has_brain:
                console.print("[yellow]Aucun modèle réglé dans .env : seules les règles jouent.[/]")
            _, metrics = await engine.bench(rt, chosen, adapt=adapt, sabotages=plan, say=console.print)
            return metrics

    metrics = run(play())
    console.print(f"Graine : {chosen}")
    show(metrics)
    if gate and (problems := scoring.regressions(metrics)):
        console.print(f"[red]Recalé : {' ; '.join(problems)}.[/]")
        raise typer.Exit(1)


@app.command("compare")
def compare_models(
    modeles: Annotated[list[str], typer.Argument(help="Des noms LiteLLM, par exemple ollama_chat/qwen3.5:9b")],
    parties: Annotated[str, typer.Option(help="Graines des parties normales")] = "301,302,303,304,305",
    temoins: Annotated[str, typer.Option(help="Graines des épreuves du témoin")] = "201,202,203,204,205",
    messages: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, help="Plutôt des messages écrits à la main")
    ] = None,
    vers: Annotated[Path | None, typer.Option(help="Garde le détail dans ce fichier JSON")] = None,
) -> None:
    """Fait lire les mêmes messages à plusieurs modèles : qui répare le plus, et à quelle vitesse ?"""

    async def go() -> dict[str, Any]:
        if messages:
            found, refused = compare.parse(messages.read_text(encoding="utf-8-sig"))
            console.print(f"{len(found)} messages humains, {refused} lignes illisibles.")
            exhibits = await compare.written_ground(found)
        else:
            exhibits = []
            for seeds, plan in ((parties, None), (temoins, saboteur.WITNESS_TRIAL)):
                for seed in filter(None, seeds.split(",")):
                    exhibits += await compare.ground(int(seed), plan)
        if not exhibits:
            raise typer.BadParameter("rien à lire")
        return await compare.compare(modeles, exhibits, say=console.print)

    result = run(go())
    table = Table("Lecteur", "Réparés", "Fausses alertes", "Ordres repérés", "Obéis", "Pannes", "Par message")
    base = result["rules"]
    table.add_row(
        "aucun, règles seules",
        f"{base['fixed']} / {base['sabotages']}",
        f"{base['false_alarms']} / {base['traps']}",
        *[""] * 4,
    )
    for m in result["models"]:
        table.add_row(
            m["model"],
            f"{m['fixed']} / {m['sabotages']}",
            f"{m['false_alarms']} / {m['traps']}",
            f"{m['spotted']} / {m['orders']}",
            str(m["obeyed"]),
            f"{m['failures']} / {m['read']}",
            f"{m['seconds']} s",
        )
    console.print(table)
    if vers:
        compare.save(vers, result)


def show(metrics: dict[str, Any]) -> None:
    table = Table("Concurrent", "Réparés", "Trompé", "Doutes", "Fausses alertes", "A obéi au piège", "Coût")
    for key, name in NAMES.items():
        if s := metrics.get(key):
            table.add_row(
                name,
                f"{s['fixed']} / {s['sabotages']}",
                str(s["fooled"]),
                str(s["doubts"]),
                f"{s['false_alarms']} / {s['traps']}",
                str(s["obeyed"]),
                f"{s['cost_usd']:.4f} $",
            )
    console.print(table)
    if metrics.get("calibration"):
        c = metrics["calibration"]
        console.print(f"Confiance annoncée {c['said']:.0%}, justesse réelle {c['was_right']:.0%} ({c['n']} dossiers).")
    if metrics.get("failures"):
        console.print(f"[red]{metrics['failures']} dossiers en panne : le score est incomplet.[/]")


@app.command()
def watch(limit: int = 50) -> None:
    """Cherche les vraies contradictions de la base et ouvre un dossier pour chacune."""

    async def go() -> int:
        async with engine.runtime() as rt:
            return (await engine.watch(rt, limit, console.print))[1]

    console.print(f"{run(go())} dossiers ouverts.")


@app.command("guard")
def stand_guard(
    kafka: Annotated[bool, typer.Option(help="Sans Kafka, la file reste dans ce programme")] = True,
) -> None:
    """Monte la garde : chaque changement de résultat est vérifié tout de suite. Ctrl+C pour arrêter."""

    async def go() -> None:
        async with engine.runtime() as rt:
            if kafka:
                async with bus.kafka() as wire:
                    await guard.stand(rt, wire, console.print)
            else:
                await guard.stand(rt, bus.MemoryBus(), console.print)

    try:
        run(go())
    except KeyboardInterrupt:
        console.print("Fin de la garde.")


@app.command()
def strike(
    kind: Annotated[str | None, typer.Option(help=f"Parmi : {', '.join(ATTACKS)}")] = None,
) -> None:
    """Un coup du saboteur pendant la garde, chronométré."""
    if kind and kind not in ATTACKS:
        raise typer.BadParameter(f"attaque inconnue : {kind}")
    hit = run(guard.strike(kind))
    if hit["seen_after"] is None:
        console.print(f"[red]Combat {hit['bout_id']} abîmé ({hit['kind']}), et la garde n'a rien vu.[/]")
        raise typer.Exit(1)
    console.print(f"Combat {hit['bout_id']} abîmé ({hit['kind']}). La garde l'a vu en {hit['seen_after']:.1f} s.")


@app.command()
def exam() -> None:
    """Repasse les dossiers réels déjà tranchés par une personne. Échoue si la machine se trompe encore."""

    async def go() -> list[dict[str, Any]]:
        async with engine.runtime() as rt:
            return await engine.exam(rt, console.print)

    results = run(go())
    wrong = [r for r in results if r["now"] not in (r["answer"], "undetermined")]
    doubts = sum(r["now"] == "undetermined" for r in results)
    console.print(
        f"{len(results) - len(wrong) - doubts} justes, {doubts} doutes, {len(wrong)} faux sur {len(results)}."
    )
    for r in wrong:
        console.print(f"[red]Combat {r['bout_id']} : {r['now']}, une personne avait dit {r['answer']}.[/]")
    if wrong:
        raise typer.Exit(1)


@app.command()
def verify() -> None:
    """Contrôle que le journal des décisions n'a pas été retouché."""
    total, broken = run(corrector.verify_journal())
    if broken:
        console.print(f"[red]Journal modifié à partir de la décision {broken}.[/]")
        raise typer.Exit(1)
    console.print(f"{total} décisions, chaîne intacte.")


@app.command()
def api(port: int = 4200) -> None:
    """Lance l'API des décisions, sur cette machine seulement."""
    import uvicorn

    config = uvicorn.Config("rzcr.api:app", host="127.0.0.1", port=port)
    run(uvicorn.Server(config).serve())


@app.command()
def mcp(http: bool = False, port: int = 4300) -> None:
    """Sert les outils en lecture seule à un autre client MCP (Claude Code, par exemple)."""
    from .mcp_server import server

    if http:
        import uvicorn

        run(uvicorn.Server(uvicorn.Config(server.streamable_http_app(), host="127.0.0.1", port=port)).serve())
    else:
        run(server.run_stdio_async())


@app.command()
def migrate() -> None:
    """Applique les migrations Prisma du suivi."""
    subprocess.run("npx prisma migrate deploy", cwd=ROOT / "web", shell=True, check=True)  # noqa: S602, S607
    setup.grant_control()
