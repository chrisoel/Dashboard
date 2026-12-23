"""Tests des Startbildschirms."""

from tkinter import ttk

import pytest

from dashboard.ansicht_enum import AnsichtTyp
from dashboard.ansichten.moduluebersicht import Moduluebersicht
from dashboard.ansichten.startbildschirm import Startbildschirm
from tests.gui_hilfen import alle, klicke


@pytest.fixture
def start(fenster_oeffnen):
    """Startbildschirm mit vollständig ausgefülltem Formular."""
    ansicht = fenster_oeffnen().aktuelle_ansicht
    ansicht.studiengang_entry.insert(0, "  Informatik ")
    ansicht.kalender.selection_set("2024-04-01")
    ansicht.zeitmodell_var.set("Teilzeit II")
    return ansicht


def test_auswahl_der_zeitmodelle(start):
    (dropdown,) = [b for b in alle(start, ttk.Combobox) if b.cget("values")]
    assert dropdown.cget("values") == ("Vollzeit", "Teilzeit I", "Teilzeit II")


@pytest.mark.parametrize("anzahl_urlaub", [0, 1, 2])
def test_speichern_fuehrt_zur_moduluebersicht(start, dialoge, anzahl_urlaub):
    app = start.master
    haken = [b for b in alle(start, ttk.Checkbutton) if "Urlaub" in str(b.cget("text"))]
    assert len(haken) == 2
    for kaestchen in haken[:anzahl_urlaub]:
        kaestchen.invoke()
    klicke(start, "Speichern")

    assert app.logik.get_einstellungen_ansicht_daten() == [
        ("Informatik", "2024-04-01", anzahl_urlaub, "TeilzeitII")
    ]
    assert dialoge.arten == ["showinfo"]
    assert isinstance(app.aktuelle_ansicht, Moduluebersicht)
    assert app.navigation is not None


def test_ohne_studiengang(start, dialoge):
    start.studiengang_entry.delete(0, "end")
    start.studiengang_entry.insert(0, "   ")
    klicke(start, "Speichern")
    assert dialoge.meldungen == [
        ("showerror", "Fehler", "Bitte geben Sie einen Studiengangsnamen ein.")
    ]
    assert start.master.logik.get_startbildschirm_ansicht_daten() == []


def test_ohne_zeitmodell(start, dialoge):
    start.zeitmodell_var.set("")
    klicke(start, "Speichern")
    assert dialoge.meldungen == [("showerror", "Fehler", "Bitte wählen Sie ein Zeitmodell aus.")]
    assert start.master.logik.get_startbildschirm_ansicht_daten() == []


def test_ohne_datum(start, dialoge):
    start.kalender.selection_clear()
    klicke(start, "Speichern")
    assert dialoge.meldungen == [
        ("showerror", "Fehler", "Ungültiges Datum. Bitte erneut auswählen.")
    ]
    assert start.master.logik.get_startbildschirm_ansicht_daten() == []


def test_fehler_beim_speichern_bleibt_auf_dem_startbildschirm(start, dialoge):
    app = start.master
    app.logik.datenbank.trennen()
    klicke(start, "Speichern")
    assert dialoge.arten == ["showerror"]
    assert "Problem beim Speichern" in dialoge.letzter_text
    assert app.aktuelle_ansicht is start


def test_vorhandener_studiengang_wird_angezeigt(app):
    app.ansicht_wechseln(AnsichtTyp.STARTBILDSCHIRM)
    ansicht = app.aktuelle_ansicht
    assert isinstance(ansicht, Startbildschirm)
    (tabelle,) = alle(ansicht, ttk.Treeview)
    assert [tabelle.item(zeile, "values") for zeile in tabelle.get_children()] == [
        ("Informatik", "2022-10-01")
    ]
