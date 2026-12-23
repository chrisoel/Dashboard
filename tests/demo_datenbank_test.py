"""Tests für das Skript, das eine Demodatenbank mit Zufallsdaten erzeugt."""

import runpy

from dashboard import demo_datenbank
from dashboard.logik import Logik


def test_demodatenbank_ist_im_dashboard_verwendbar(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(demo_datenbank.__file__, run_name="__main__")
    assert "test_studienfortschritt.db" in capsys.readouterr().out

    logik = Logik(tmp_path / "test_studienfortschritt.db")
    assert logik.starten()
    try:
        assert logik.get_startbildschirm_ansicht_daten() == [("Informatik", "2023-10-01")]
        assert len(logik.get_moduluebersicht_ansicht_daten()) == 8
        tage = [zeile[3] for zeile in logik.get_studienfortschritt_ansicht_daten()]
        assert tage == [f"2023-10-{tag:02}" for tag in range(1, 11)]
    finally:
        logik.beenden()


def test_vorhandene_demodatenbank_wird_ersetzt(tmp_path):
    pfad = tmp_path / "demo.db"
    pfad.write_text("alter Inhalt", encoding="utf-8")
    verbindung = demo_datenbank.erstelle_leere_db(pfad)
    try:
        assert verbindung.execute("SELECT * FROM sqlite_master;").fetchall() == []
    finally:
        verbindung.close()
