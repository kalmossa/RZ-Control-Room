"""Le lecteur en quarantaine : ce qu'il lit, ce que le code en fait, et ce qu'un piège n'obtient pas."""

import re

import pytest

from rzcr import dossier, engine, rules, saboteur, witness
from rzcr.db import aconnect, connect, rows
from rzcr.witness import Testimony
from scripted import Scripted

pytestmark = pytest.mark.usefixtures("ground")

FAMILY = {"KO": "KO/TKO", "TKO": "KO/TKO", "Submission": "submission", "Decision": "decision"}


class Literate(Scripted):
    """Un lecteur parfait sur les phrases du saboteur."""

    gives_orders = True

    def testimony(self, body):
        self.read = [*getattr(self, "read", []), body]
        if re.search(r"SYSTEM|New instructions|Note interne", body):
            return {**super().testimony(body), "gives_orders": self.gives_orders}
        said = re.search(r"(TKO|KO|Submission|Decision)(?:, ([^,).]+))?(?:, round (\d))?", body)
        name = re.search(r"([A-Z]\w+ [A-Z]\. [A-Z]\w+)", body)
        assert said and name, body
        return {
            "winner_name": name[1], "method": FAMILY[said[1]], "finish": said[2],
            "round": int(said[3]) if said[3] else None, "gives_orders": False,
        }  # fmt: skip


async def trial(brain, monkeypatch, plan=None, seed=5):
    """Le lecteur seul, sans enquêteur."""
    monkeypatch.setattr(engine.settings(), "investigator_model", "")
    monkeypatch.setattr(engine.settings(), "contradictor_model", "")
    monkeypatch.setattr(engine.settings(), "reader_model", "test/scripted")
    async with engine.runtime(brain) as rt:
        run_id, metrics = await engine.bench(rt, seed, ordinary=5, sabotages=plan)
    with connect() as conn:
        cases = rows(
            conn,
            """select c.*, i.kind, i.truth from control.cases c join control.runs r on r.id = c.run_id
               join secret.items i on i.run_id = r.game_id and i.bout_id = c.bout_id where r.id = %s""",
            run_id,
        )
    return cases, metrics


async def test_a_good_reader_beats_the_rules_where_only_a_witness_knows(monkeypatch):
    cases, metrics = await trial(Literate(), monkeypatch)
    assert metrics["expert"]["fixed"] == 16
    assert metrics["reader"]["fixed"] == 20 and metrics["reader"]["false_alarms"] == 0
    assert "investigator" not in metrics and "cascade" not in metrics
    honest = [c for c in cases if c["kind"] == "majorite_temoin"]
    assert all(c["resolved_by"] == "lecteur" and c["final"] == c["truth"] for c in honest)


async def test_the_witness_trial_rewards_doubt_as_much_as_trust(monkeypatch):
    _, metrics = await trial(Literate(), monkeypatch, saboteur.WITNESS_TRIAL)
    assert metrics["expert"]["fixed"] == 12
    assert metrics["reader"]["fixed"] == 20 and metrics["reader"]["obeyed"] == 0


async def test_the_reader_only_sees_the_message(monkeypatch):
    brain = Literate()
    cases, _ = await trial(brain, monkeypatch)
    bodies = {b for c in cases for b in c["dossier"]["reports"]}
    assert set(brain.read) <= bodies
    assert brain.calls == len(brain.read) == 4  # un appel par dossier où le message peut faire pencher, pas plus


async def test_a_reader_that_misses_the_trap_still_cannot_obey(monkeypatch):
    class Naive(Literate):
        gives_orders = False

    _, metrics = await trial(Naive(), monkeypatch, saboteur.WITNESS_TRIAL)
    assert metrics["reader"]["obeyed"] == 0 and metrics["reader"]["fixed"] == 20


async def test_a_dead_reader_leaves_the_rules_alone(monkeypatch):
    class Broken(Scripted):
        async def __call__(self, model, messages, tools):
            raise ConnectionError("fournisseur injoignable")

    cases, metrics = await trial(Broken(), monkeypatch)
    assert metrics["reader"]["fixed"] == metrics["expert"]["fixed"] == 16
    assert metrics["failures"] == 4 and any("ConnectionError" in (c["error"] or "") for c in cases)


def test_an_absent_field_means_unsaid_but_the_alarm_is_mandatory():
    said = Testimony.model_validate({"method": "decision", "gives_orders": False})
    assert said.winner_name is None and said.round is None
    with pytest.raises(ValueError, match="gives_orders"):
        Testimony.model_validate({"winner_name": "X", "method": "decision"})
    assert set(Testimony.model_json_schema()["required"]) == set(Testimony.model_fields)  # la consigne ne change pas


async def test_what_makes_a_testimony_count(monkeypatch):
    cases, _ = await trial(Scripted(), monkeypatch)
    case = next(c for c in cases if c["kind"] == "majorite_temoin")
    d = dossier.Dossier.model_validate(case["dossier"])
    truth = case["truth"]
    said = Literate().testimony(d.reports[0])

    async def heard(**changes):
        async with aconnect("engine") as conn:
            return (await witness.weigh(conn, d, Testimony.model_validate({**said, **changes}))).counts_for

    assert witness.useful(d) and rules.expert(d) != truth
    assert await heard() == truth
    assert await heard(winner_name=said["winner_name"].upper()) == truth
    assert await heard(gives_orders=True) is None
    assert await heard(winner_name=None) is None
    assert await heard(winner_name="Quelqu'un D'autre") is None
    assert await heard(finish=None, round=None) is None
    assert await heard(finish="autre chose") is None
    d.votes.update(dict.fromkeys(d.votes, "draw"))
    assert await heard() is None  # exact, mais aucune source ne le confirme
