"""Tests des Hauptfensters: Start, Navigation und Beenden."""

import runpy
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import pytest
from matplotlib import pyplot as plt

from dashboard import dashboard_gui, datenbank_zugriff
from dashboard.ansicht_enum import AnsichtTyp
from dashboard.ansichten.einstellungen import Einstellungen
from dashboard.ansichten.moduluebersicht import Moduluebersicht
from dashboard.ansichten.startbildschirm import Startbildschirm
from dashboard.ansichten.studienfortschritt import Studienfortschritt
from dashboard.ansichten.zeitmanagement import Zeitmanagement
from dashboard.dashboard_gui import Dashboard
from tests.gui_hilfen import alle, klicke, popups


def existiert(app):
    try:
        return bool(app.winfo_exists())
    except tk.TclError:
        return False


def test_erster_start_fragt_nach_dem_studienstart(fenster_oeffnen):
    app = fenster_oeffnen()
    assert app.title() == "IU Dashboard"
    assert isinstance(app.aktuelle_ansicht, Startbildschirm)
    assert app.navigation is None


def test_start_mit_studiengang_zeigt_die_moduluebersicht(app):
    assert isinstance(app.aktuelle_ansicht, Moduluebersicht)
    assert [b.cget("text") for b in alle(app.navigation, ttk.Button)] == [
        "Modulübersicht",
        "Studienfortschritt",
        "Zeitmanagement",
        "Einstellungen",
    ]


@pytest.mark.parametrize(
    ("schaltflaeche", "klasse"),
    [
        ("Studienfortschritt", Studienfortschritt),
        ("Zeitmanagement", Zeitmanagement),
        ("Einstellungen", Einstellungen),
        ("Modulübersicht", Moduluebersicht),
    ],
)
def test_navigation_wechselt_die_ansicht(app, schaltflaeche, klasse):
    vorher = app.aktuelle_ansicht
    klicke(app.navigation, schaltflaeche)
    app.update()

    assert isinstance(app.aktuelle_ansicht, klasse)
    assert app.aktuelle_ansicht.winfo_ismapped()
    assert not vorher.winfo_exists(), "Die alte Ansicht muss freigegeben werden."


def test_navigation_wird_nur_einmal_erstellt(app):
    navigation = app.navigation
    app.navigation_erstellen()
    assert app.navigation is navigation
    assert len(alle(app, ttk.Button)) == 4 + 3  # Navigation + Modulübersicht


def test_offener_dialog_uebersteht_den_ansichtswechsel(app):
    uebersicht = app.aktuelle_ansicht
    uebersicht.modul_hinzufuegen_popup()
    (popup,) = popups(uebersicht)
    klicke(app.navigation, "Einstellungen")
    app.update()

    assert popup.winfo_exists()
    assert not uebersicht.winfo_ismapped()


def test_fenster_schliessen_beendet_alles(app):
    """
    Früher blieb die Datenbank offen, und die von pyplot angelegten versteckten Fenster
    ließen das Programm nach dem Schließen weiterlaufen.
    """
    logik = app.logik
    app.ansicht_wechseln(AnsichtTyp.ZEITMANAGEMENT)
    assert plt.get_fignums() == []

    app.tk.eval(app.tk.eval("wm protocol . WM_DELETE_WINDOW"))  # Klick auf das Schließen-Symbol
    assert not existiert(app)
    assert logik.datenbank.verbindung is None


def test_start_als_skript(studium, db_pfad, monkeypatch):
    """`python dashboard/dashboard_gui.py`: Suchpfad, Standarddatenbank und Hauptschleife."""
    gestartet = []

    def hauptschleife(fenster, _n=0):
        gestartet.append((fenster.title(), type(fenster.aktuelle_ansicht)))
        fenster.beenden()

    monkeypatch.setattr(datenbank_zugriff, "STANDARD_DB_PFAD", db_pfad)
    monkeypatch.setattr(tk.Tk, "mainloop", hauptschleife)
    monkeypatch.setattr(sys, "path", list(sys.path))
    runpy.run_path(str(Path(dashboard_gui.__file__)), run_name="__main__")

    assert gestartet == [("IU Dashboard", Moduluebersicht)]


def test_datenbankpfad_wird_weitergereicht(fenster_oeffnen, db_pfad):
    app = fenster_oeffnen()
    assert isinstance(app, Dashboard)
    assert app.logik.datenbank.db_pfad == db_pfad
