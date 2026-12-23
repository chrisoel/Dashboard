"""Gemeinsame Fixtures. Alle Datenbanken liegen in tmp_path, nie im Ordner data/."""

import contextlib
import tkinter as tk
from tkinter import messagebox

import pytest

from dashboard.dashboard_gui import Dashboard
from dashboard.datenbank_zugriff import DatenbankZugriff
from dashboard.logik import Logik
from tests.gui_hilfen import Dialoge

STUDIENGANG = ("Informatik", "2022-10-01", 1, "TeilzeitI")


@pytest.fixture
def db_pfad(tmp_path):
    return tmp_path / "test_datenbank.db"


@pytest.fixture
def db(db_pfad):
    """Gestarteter Datenbankzugriff auf eine leere Datenbank."""
    datenbank = DatenbankZugriff(db_pfad)
    assert datenbank.starten()
    yield datenbank
    datenbank.trennen()


@pytest.fixture
def logik(db_pfad):
    """Gestartete Logik-Schicht mit leerer Datenbank."""
    logik = Logik(db_pfad)
    assert logik.starten()
    yield logik
    logik.beenden()


@pytest.fixture
def studium(logik):
    """Logik-Schicht mit angelegtem Studiengang und zwölf Semestern."""
    assert logik.set_startbildschirm_ansicht_daten(STUDIENGANG)
    return logik


@pytest.fixture(autouse=True)
def dialoge(monkeypatch):
    """Ersetzt die Meldungsfenster, die sonst auf einen Klick warten würden."""
    aufzeichnung = Dialoge()
    for art in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(messagebox, art, aufzeichnung.melder(art))
    monkeypatch.setattr(messagebox, "askyesno", aufzeichnung.fragen)
    return aufzeichnung


@pytest.fixture
def fenster_oeffnen(db_pfad, monkeypatch):
    """
    Öffnet das echte Hauptfenster und schließt es nach dem Test.

    Fehler in tkinter-Callbacks landen sonst nur auf stderr; hier lassen sie den Test scheitern.
    """
    fehler = []
    monkeypatch.setattr(
        tk.Tk, "report_callback_exception", lambda _self, _typ, wert, _tb: fehler.append(wert)
    )
    geoeffnet = []

    def oeffnen():
        app = Dashboard(db_pfad)
        geoeffnet.append(app)
        app.update()
        return app

    yield oeffnen

    for app in geoeffnet:
        app.logik.beenden()
        with contextlib.suppress(tk.TclError):  # vom Test bereits geschlossen
            app.destroy()
    assert fehler == []


@pytest.fixture
def app(studium, fenster_oeffnen):
    """Hauptfenster mit angelegtem Studiengang (zeigt die Modulübersicht)."""
    return fenster_oeffnen()
