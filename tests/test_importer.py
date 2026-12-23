from rzcr import importer
from rzcr.config import settings


def test_a_dump_goes_to_the_configured_database(monkeypatch, tmp_path, ground):
    ran = []
    monkeypatch.setattr(importer.subprocess, "run", lambda command, **_: ran.append(command))
    dump = tmp_path / "x.dump"
    dump.touch()
    importer.restore_dump(dump)
    assert ran[0][ran[0].index("-d") + 1] == settings().db_name
    # Rien d'autre que le sport : ni comptes, ni paiements.
    assert [ran[0][i + 1] for i, x in enumerate(ran[0]) if x == "-t"] == ["fighters", "events", "event_fights"]
