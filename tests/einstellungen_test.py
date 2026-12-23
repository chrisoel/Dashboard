"""Tests der Einstellungen."""

import tkinter as tk
from pathlib import Path

import pytest

from dashboard.ansicht_enum import AnsichtTyp
from tests.gui_hilfen import klicke


@pytest.fixture
def einstellungen(app):
    app.ansicht_wechseln(AnsichtTyp.EINSTELLUNGEN)
    return app.aktuelle_ansicht


def gespeichert(ansicht):
    return ansicht.master.logik.get_einstellungen_ansicht_daten()


@pytest.mark.parametrize(
    ("daten", "urlaub", "zeitmodell"),
    [
        (("Informatik", "2022-10-01", 0, "Vollzeit"), (0, 0), "Vollzeit"),
        (("BWL", "2023-04-01", 1, "TeilzeitI"), (1, 0), "Teilzeit I"),
        (("Jura", "2024-01-15", 2, "TeilzeitII"), (1, 1), "Teilzeit II"),
    ],
)
def test_gespeicherte_werte_werden_angezeigt(app, daten, urlaub, zeitmodell):
    assert app.logik.set_einstellungen_ansicht_daten("UPDATE", daten)
    app.ansicht_wechseln(AnsichtTyp.EINSTELLUNGEN)
    ansicht = app.aktuelle_ansicht

    assert ansicht.studiengang_entry.get() == daten[0]
    assert ansicht.kalender.get_date() == daten[1]
    assert (ansicht.urlaub_var1.get(), ansicht.urlaub_var2.get()) == urlaub
    assert ansicht.zeitmodell_combobox.get() == zeitmodell


def test_ohne_gespeicherte_daten_bleiben_die_felder_leer(app):
    app.logik.datenbank.manipulieren("DELETE FROM studiengang;")
    app.ansicht_wechseln(AnsichtTyp.EINSTELLUNGEN)
    assert app.aktuelle_ansicht.studiengang_entry.get() == ""
    assert app.aktuelle_ansicht.zeitmodell_combobox.get() == "Vollzeit"


def test_aenderungen_speichern(einstellungen, dialoge):
    einstellungen.studiengang_entry.delete(0, "end")
    einstellungen.studiengang_entry.insert(0, " BWL ")
    einstellungen.kalender.selection_set("2023-04-01")
    einstellungen.urlaub_var2.set(1)
    einstellungen.zeitmodell_combobox.set("Teilzeit II")
    klicke(einstellungen, "Änderungen speichern")

    assert gespeichert(einstellungen) == [("BWL", "2023-04-01", 2, "TeilzeitII")]
    assert dialoge.meldungen == [("showinfo", "Erfolg", "Änderungen erfolgreich gespeichert.")]


def test_leerer_studiengang_wird_abgelehnt(einstellungen, dialoge):
    vorher = gespeichert(einstellungen)
    einstellungen.studiengang_entry.delete(0, "end")
    klicke(einstellungen, "Änderungen speichern")
    assert dialoge.meldungen == [("showerror", "Fehler", "Bitte einen Studiengang eingeben.")]
    assert gespeichert(einstellungen) == vorher


def test_fehler_beim_speichern_wird_gemeldet(einstellungen, dialoge):
    einstellungen.master.logik.datenbank.trennen()
    klicke(einstellungen, "Änderungen speichern")
    assert dialoge.meldungen == [
        ("showerror", "Fehler", "Änderungen konnten nicht gespeichert werden.")
    ]


def test_loeschen_erst_nach_bestaetigung(einstellungen, dialoge, db_pfad):
    dialoge.antwort = False
    klicke(einstellungen, "Alle Daten löschen")
    assert dialoge.arten == ["askyesno"]
    assert db_pfad.exists()
    assert len(gespeichert(einstellungen)) == 1


def test_loeschen_entfernt_die_datenbank_und_schliesst_das_fenster(einstellungen, dialoge, db_pfad):
    app = einstellungen.master
    klicke(einstellungen, "Alle Daten löschen")
    assert dialoge.arten == ["askyesno", "showinfo"]
    assert not db_pfad.exists()
    with pytest.raises(tk.TclError):
        app.winfo_exists()


def test_gescheitertes_loeschen_laesst_die_anwendung_weiterlaufen(
    einstellungen, dialoge, monkeypatch
):
    def gesperrt(_pfad, missing_ok=False):
        raise PermissionError("Datei wird verwendet")

    monkeypatch.setattr(Path, "unlink", gesperrt)
    klicke(einstellungen, "Alle Daten löschen")
    assert dialoge.arten == ["askyesno", "showerror"]
    assert einstellungen.winfo_exists()
    assert len(gespeichert(einstellungen)) == 1
