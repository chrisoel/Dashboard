"""Tests der Logik-Schicht."""

import pytest

from dashboard.logik import Logik

MODUL = (1, "Softwareentwicklung", "SE1", "Offen", 5, "2023-10-01")


def test_starten_und_beenden(db_pfad):
    logik = Logik(db_pfad)
    assert logik.starten()
    assert logik.datenbank.verbindung is not None
    logik.beenden()
    assert logik.datenbank.verbindung is None


def test_starten_meldet_fehler_der_datenbank(tmp_path):
    assert Logik(tmp_path).starten() is False  # Ordner statt Datei


def test_starten_faengt_unerwartete_fehler_ab(db_pfad, monkeypatch, caplog):
    logik = Logik(db_pfad)

    def kaputt():
        raise RuntimeError("unerwartet")

    monkeypatch.setattr(logik.datenbank, "starten", kaputt)
    assert logik.starten() is False
    assert "unerwartet" in caplog.text


def test_leere_datenbank_liefert_leere_ansichten(logik):
    assert logik.get_startbildschirm_ansicht_daten() == []
    assert logik.get_moduluebersicht_ansicht_daten() == []
    assert logik.get_studienfortschritt_ansicht_daten() == []
    assert logik.get_einstellungen_ansicht_daten() == []


def test_unbekannte_ansicht_liefert_leere_liste(logik, caplog):
    assert logik.get_daten_ansicht("gibt_es_nicht") == []
    assert "gibt_es_nicht" in caplog.text


def test_studiengang_speichern_und_lesen(studium):
    assert studium.get_startbildschirm_ansicht_daten() == [("Informatik", "2022-10-01")]
    assert studium.get_einstellungen_ansicht_daten() == [
        ("Informatik", "2022-10-01", 1, "TeilzeitI")
    ]


def test_studiengang_mit_falscher_anzahl_werte(logik):
    assert logik.set_startbildschirm_ansicht_daten(("Informatik", "2022-10-01")) is False
    assert logik.get_startbildschirm_ansicht_daten() == []


def test_modul_einfuegen_aktualisieren_und_loeschen(studium):
    assert studium.set_moduluebersicht_ansicht_daten("INSERT", MODUL)
    assert studium.get_moduluebersicht_ansicht_daten() == [(1, *MODUL)]

    neu = ("Softwareentwicklung II", "SE2", "Abgeschlossen", 10, "2023-12-01")
    assert studium.set_moduluebersicht_ansicht_daten("UPDATE", (1, *neu))
    assert studium.get_moduluebersicht_ansicht_daten() == [(1, 1, *neu)]

    assert studium.set_moduluebersicht_ansicht_daten("DELETE", (1,))
    assert studium.get_moduluebersicht_ansicht_daten() == []


@pytest.mark.parametrize(
    ("aktion", "daten"),
    [
        ("UNSINN", MODUL),
        ("INSERT", (1, "zu wenige Werte")),
        ("INSERT", (1, "Mathe", "MA", "Offen", 7, "2023-10-01")),
    ],
    ids=["unbekannte Aktion", "fehlende Werte", "ungültige ECTS"],
)
def test_fehlgeschlagene_modulaktionen(studium, aktion, daten):
    assert studium.set_moduluebersicht_ansicht_daten(aktion, daten) is False
    assert studium.get_moduluebersicht_ansicht_daten() == []
    assert studium.get_studienfortschritt_ansicht_daten() == []


def test_modulaenderungen_schreiben_den_verlauf_fort(studium):
    """Früher wurde der Verlauf nie geschrieben und das Diagramm blieb immer leer."""

    def stand():
        ((offen, in_bearbeitung, abgeschlossen, _tag, start),) = (
            studium.get_studienfortschritt_ansicht_daten()
        )
        assert start == "2022-10-01"
        return offen, in_bearbeitung, abgeschlossen

    studium.set_moduluebersicht_ansicht_daten("INSERT", MODUL)
    assert stand() == (1, 0, 0)
    studium.set_moduluebersicht_ansicht_daten(
        "UPDATE", (1, "Softwareentwicklung", "SE1", "Abgeschlossen", 5, "2023-10-01")
    )
    assert stand() == (0, 0, 1)
    studium.set_moduluebersicht_ansicht_daten("DELETE", (1,))
    assert stand() == (0, 0, 0)


def test_zeitmanagement_zaehlt_nur_abgeschlossene_module(studium):
    for kuerzel, status, ects in (
        ("A", "Abgeschlossen", 5),
        ("B", "Abgeschlossen", 10),
        ("C", "Offen", 5),
    ):
        studium.set_moduluebersicht_ansicht_daten(
            "INSERT", (1, kuerzel, kuerzel, status, ects, "2023-10-01")
        )
    assert studium.get_zeitmanagement_ansicht_daten() == [
        ("Informatik", "TeilzeitI", "2022-10-01", 15, 2)
    ]


def test_einstellungen_aendern_und_datenbank_loeschen(studium, db_pfad):
    neu = ("BWL", "2023-04-01", 0, "Vollzeit")
    assert studium.set_einstellungen_ansicht_daten("UPDATE", neu)
    assert studium.get_einstellungen_ansicht_daten() == [neu]

    assert studium.set_einstellungen_ansicht_daten("DELETE")
    assert not db_pfad.exists()
