"""Tests der Modulübersicht: Anlegen, Bearbeiten und Löschen von Modulen."""

import pytest

from tests.gui_hilfen import klicke, popups

MATHE = (1, "Mathematik I", "MA1", "Offen", 5, "2023-10-01")
STATISTIK = (2, "Statistik", "ST", "In Bearbeitung", 10, "2024-04-15")


@pytest.fixture
def uebersicht(studium, fenster_oeffnen):
    """Modulübersicht mit zwei gespeicherten Modulen."""
    for modul in (MATHE, STATISTIK):
        assert studium.set_moduluebersicht_ansicht_daten("INSERT", modul)
    return fenster_oeffnen().aktuelle_ansicht


def tabelle(ansicht):
    return [
        tuple(str(wert) for wert in ansicht.tree.item(zeile, "values"))
        for zeile in ansicht.tree.get_children()
    ]


def gespeichert(ansicht):
    return ansicht.master.logik.get_moduluebersicht_ansicht_daten()


def waehle(ansicht, *nummern):
    zeilen = ansicht.tree.get_children()
    ansicht.tree.selection_set([zeilen[nr] for nr in nummern])


def ausfuellen(ansicht, *werte):
    semester, name, kuerzel, status, ects, datum = werte
    ansicht.semester_combobox.set(semester)
    for feld, text in ((ansicht.modulname_entry, name), (ansicht.kuerzel_entry, kuerzel)):
        feld.delete(0, "end")
        feld.insert(0, text)
    ansicht.status_combobox.set(status)
    ansicht.ects_combobox.set(ects)
    ansicht.kalender.selection_set(datum)


def test_gespeicherte_module_werden_angezeigt(uebersicht):
    assert tabelle(uebersicht) == [
        ("1", "1", "Mathematik I", "MA1", "Offen", "5", "2023-10-01"),
        ("2", "2", "Statistik", "ST", "In Bearbeitung", "10", "2024-04-15"),
    ]


def test_modul_hinzufuegen(uebersicht, dialoge):
    klicke(uebersicht, "Modul hinzufügen")
    (popup,) = popups(uebersicht)
    assert popup.title() == "Neues Modul hinzufügen"
    assert uebersicht.semester_combobox.cget("values") == tuple(str(nr) for nr in range(1, 13))

    ausfuellen(uebersicht, "12", " Datenbanken ", "DB", "Abgeschlossen", "5", "2024-10-01")
    klicke(popup, "Speichern")

    neu = (3, 12, "Datenbanken", "DB", "Abgeschlossen", 5, "2024-10-01")
    assert gespeichert(uebersicht)[2] == neu
    assert len(tabelle(uebersicht)) == 3
    assert dialoge.arten == ["showinfo"]
    assert not popup.winfo_exists()


def test_unvollstaendige_eingaben_werden_abgelehnt(uebersicht, dialoge):
    klicke(uebersicht, "Modul hinzufügen")
    (popup,) = popups(uebersicht)
    ausfuellen(uebersicht, "1", "   ", "DB", "Offen", "5", "2024-10-01")
    klicke(popup, "Speichern")

    assert dialoge.meldungen == [("showerror", "Fehler", "Bitte alle Pflichtfelder ausfüllen!")]
    assert popup.winfo_exists()
    assert len(gespeichert(uebersicht)) == 2


def test_doppeltes_kuerzel_laesst_den_dialog_offen(uebersicht, dialoge):
    klicke(uebersicht, "Modul hinzufügen")
    (popup,) = popups(uebersicht)
    ausfuellen(uebersicht, "1", "Mathe", "MA1", "Offen", "5", "2024-10-01")
    klicke(popup, "Speichern")

    assert dialoge.meldungen == [("showerror", "Fehler", "Modul konnte nicht gespeichert werden.")]
    assert popup.winfo_exists()
    assert len(gespeichert(uebersicht)) == 2


def test_bearbeiten_uebernimmt_die_vorhandenen_werte(uebersicht):
    """Früher stand das Startdatum immer auf heute (Calendar kennt kein set_date)."""
    waehle(uebersicht, 1)
    klicke(uebersicht, "Modul bearbeiten")
    (popup,) = popups(uebersicht)

    assert popup.title() == "Modul bearbeiten"
    assert uebersicht.semester_combobox.get() == "2"
    assert uebersicht.modulname_entry.get() == "Statistik"
    assert uebersicht.kuerzel_entry.get() == "ST"
    assert uebersicht.status_combobox.get() == "In Bearbeitung"
    assert uebersicht.ects_combobox.get() == "10"
    assert uebersicht.kalender.get_date() == "2024-04-15"


def test_bearbeitetes_modul_wird_gespeichert(uebersicht, dialoge):
    """Früher scheiterte jedes Bearbeiten mit "Modul konnte nicht gespeichert werden."."""
    waehle(uebersicht, 1)
    klicke(uebersicht, "Modul bearbeiten")
    (popup,) = popups(uebersicht)
    ausfuellen(uebersicht, "3", "Statistik II", "ST2", "Abgeschlossen", "5", "2024-05-01")
    klicke(popup, "Speichern")

    assert dialoge.arten == ["showinfo"]
    assert gespeichert(uebersicht) == [
        (1, *MATHE),
        (2, 3, "Statistik II", "ST2", "Abgeschlossen", 5, "2024-05-01"),
    ]
    assert tabelle(uebersicht)[1][2] == "Statistik II"


def test_unlesbares_datum_verhindert_das_bearbeiten_nicht(uebersicht, caplog):
    uebersicht.master.logik.datenbank.manipulieren("UPDATE modul SET modulStart = 'irgendwann';")
    uebersicht.tree.delete(*uebersicht.tree.get_children())
    uebersicht.lade_daten()
    waehle(uebersicht, 0)
    klicke(uebersicht, "Modul bearbeiten")

    assert uebersicht.modulname_entry.get() == "Mathematik I"
    assert "Fehler beim Setzen des Datums" in caplog.text


def test_modul_loeschen(uebersicht, dialoge):
    waehle(uebersicht, 0)
    klicke(uebersicht, "Modul löschen")
    assert gespeichert(uebersicht) == [(2, *STATISTIK)]
    assert [zeile[0] for zeile in tabelle(uebersicht)] == ["2"]
    assert dialoge.meldungen == []


def test_fehler_beim_loeschen_behaelt_die_zeile(uebersicht, dialoge):
    uebersicht.master.logik.datenbank.trennen()
    waehle(uebersicht, 0)
    klicke(uebersicht, "Modul löschen")
    assert dialoge.meldungen == [("showerror", "Fehler", "Das Modul konnte nicht gelöscht werden.")]
    assert len(tabelle(uebersicht)) == 2


@pytest.mark.parametrize("schaltflaeche", ["Modul bearbeiten", "Modul löschen"])
@pytest.mark.parametrize("auswahl", [(), (0, 1)], ids=["keine", "mehrere"])
def test_genau_ein_modul_muss_ausgewaehlt_sein(uebersicht, dialoge, schaltflaeche, auswahl):
    """Früher endete eine Mehrfachauswahl in einem unsichtbaren TclError."""
    waehle(uebersicht, *auswahl)
    klicke(uebersicht, schaltflaeche)
    assert dialoge.meldungen == [("showerror", "Fehler", "Bitte ein Modul auswählen.")]
    assert popups(uebersicht) == []
    assert len(gespeichert(uebersicht)) == 2
