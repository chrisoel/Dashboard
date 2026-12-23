"""Tests der Datenbankzugriffsschicht."""

import datetime
import sqlite3
import time
from pathlib import Path

import pytest

from dashboard import datenbank_zugriff
from dashboard.datenbank_zugriff import DatenbankZugriff

STUDIENGANG_EINFUEGEN = """
INSERT INTO studiengang
    (studiengangName, startDatumStudium, urlaubsSemester, zeitModell, uniqueConstraint)
VALUES (?, ?, ?, ?, ?);
"""
MODUL = ("Softwareentwicklung", "SE1", "Offen", 5, "2023-10-01")


@pytest.fixture
def db_mit_studiengang(db):
    assert db.studiengang_speichern("Informatik", "2022-10-01", 0, "Vollzeit")
    return db


def objekte(db, typ):
    zeilen = db.abfragen("SELECT name FROM sqlite_master WHERE type = ?;", (typ,))
    return {name for (name,) in zeilen if not name.startswith("sqlite_")}


def verlauf(db):
    return db.abfragen(
        "SELECT modulOffen, modulInBearbeitung, modulAbgeschlossen, zeitpunkt FROM verlauf;"
    )


# --- Verbindung und Aufbau ---


def test_starten_legt_tabellen_und_views_an(db):
    assert objekte(db, "table") == {
        "modul",
        "pruefungsleistung",
        "semester",
        "studiengang",
        "verlauf",
    }
    assert objekte(db, "view") == {
        "einstellungen",
        "moduluebersicht",
        "startbildschirm",
        "studienfortschritt",
        "zeitmanagement",
    }


def test_standardpfad_liegt_im_datenordner():
    pfad = DatenbankZugriff().db_pfad
    assert pfad == Path(datenbank_zugriff.__file__).parent.parent / "data" / "datenbank.db"


def test_fehlendes_verzeichnis_wird_angelegt(tmp_path):
    db = DatenbankZugriff(str(tmp_path / "neu" / "tief" / "test.db"))
    assert (tmp_path / "neu" / "tief").is_dir()
    assert db.starten()
    db.trennen()


def test_dateiname_ohne_verzeichnis(tmp_path, monkeypatch):
    """Früher: FileNotFoundError durch os.makedirs("")."""
    monkeypatch.chdir(tmp_path)
    db = DatenbankZugriff("nur_name.db")
    assert db.starten()
    db.trennen()
    assert (tmp_path / "nur_name.db").is_file()


def test_starten_schlaegt_fehl_wenn_pfad_ein_ordner_ist(tmp_path):
    db = DatenbankZugriff(tmp_path)
    assert db.starten() is False
    assert db.verbindung is None


def test_trennen_und_wieder_verbinden_behaelt_daten(db_mit_studiengang):
    db = db_mit_studiengang
    db.trennen()
    assert db.verbindung is None
    db.trennen()  # zweites Trennen ist erlaubt

    db.verbinden()
    assert db.abfragen("SELECT studiengangName FROM studiengang;") == [("Informatik",)]


def test_erneutes_starten_behaelt_daten(db_mit_studiengang):
    db_mit_studiengang.initialisieren()
    assert db_mit_studiengang.abfragen("SELECT COUNT(*) FROM studiengang;") == [(1,)]


def test_fehlerhafte_yaml_dateien_verhindern_die_uebrigen_nicht(tmp_path, monkeypatch, caplog):
    daten = tmp_path / "yaml"
    daten.mkdir()
    (daten / "a_kaputt.yaml").write_text("tabelle: [", encoding="utf-8")
    (daten / "b_tabelle.yaml").write_text(
        "tabelle: falsch\nspalten:\n  id: 'INTEGER CHECK ('\n", encoding="utf-8"
    )
    (daten / "c_view.yaml").write_text("views:\n  v:\n    - KEIN SQL\n", encoding="utf-8")
    (daten / "d_gut.yaml").write_text("tabelle: gut\nspalten:\n  id: INTEGER\n", encoding="utf-8")
    monkeypatch.setattr(datenbank_zugriff, "DATEN_VERZEICHNIS", daten)

    db = DatenbankZugriff(tmp_path / "test.db")
    db.starten()

    assert objekte(db, "table") == {"gut"}
    db.trennen()
    for datei in ("a_kaputt.yaml", "b_tabelle.yaml", "c_view.yaml"):
        assert datei in caplog.text


# --- Abfragen und Manipulieren ---


def test_daten_einfuegen_aendern_und_loeschen(db):
    assert db.manipulieren(STUDIENGANG_EINFUEGEN, ("Informatik", "2022-10-01", 0, "Vollzeit", 1))
    assert db.abfragen("SELECT studiengangName, zeitModell FROM studiengang;") == [
        ("Informatik", "Vollzeit")
    ]

    assert db.manipulieren("UPDATE studiengang SET zeitModell = ?;", ("TeilzeitI",))
    assert db.abfragen("SELECT zeitModell FROM studiengang;") == [("TeilzeitI",)]

    assert db.manipulieren("DELETE FROM studiengang WHERE uniqueConstraint = ?;", (1,))
    assert db.abfragen("SELECT * FROM studiengang;") == []


def test_parameter_werden_nicht_als_sql_ausgefuehrt(db_mit_studiengang):
    sql = "SELECT * FROM studiengang WHERE studiengangName = ?;"
    assert db_mit_studiengang.abfragen(sql, ("' OR 1=1; --",)) == []


@pytest.mark.parametrize(
    "daten",
    [
        ("Informatik", "2022-10-01", -1, "Vollzeit", 1),
        ("Informatik", "2022-10-01", 0, "Nebenbei", 1),
        (None, "2022-10-01", 0, "Vollzeit", 1),
    ],
    ids=["negative Urlaubssemester", "unbekanntes Zeitmodell", "ohne Name"],
)
def test_ungueltige_studiengaenge_werden_abgelehnt(db, daten):
    assert db.manipulieren(STUDIENGANG_EINFUEGEN, daten) is False
    assert db.abfragen("SELECT * FROM studiengang;") == []


def test_fehlgeschlagener_befehl_haelt_keine_transaktion_offen(db, db_pfad):
    """Früher blieb die Transaktion offen und sperrte die Datei für andere Verbindungen."""
    assert not db.manipulieren(STUDIENGANG_EINFUEGEN, (None, "2022-10-01", 0, "Vollzeit", 1))

    zweite = sqlite3.connect(db_pfad, timeout=0)
    try:
        with zweite:
            zweite.execute(STUDIENGANG_EINFUEGEN, ("Informatik", "2022-10-01", 0, "Vollzeit", 1))
    finally:
        zweite.close()
    assert db.abfragen("SELECT studiengangName FROM studiengang;") == [("Informatik",)]


def test_fehlerhafte_abfrage_wird_gemeldet(db):
    with pytest.raises(sqlite3.OperationalError):
        db.abfragen("SELECT * FROM gibt_es_nicht;")


def test_ohne_verbindung(db):
    db.trennen()
    assert db.manipulieren("DELETE FROM modul;") is False
    with pytest.raises(sqlite3.ProgrammingError):
        db.abfragen("SELECT 1;")


# --- Studiengang und Semester ---


def test_studiengang_speichern_legt_zwoelf_semester_an(db_mit_studiengang):
    zeilen = db_mit_studiengang.abfragen(
        "SELECT studiengangID, semesterNR, istUrlaubSemester FROM semester ORDER BY semesterNR;"
    )
    assert zeilen == [(1, nr, 0) for nr in range(1, 13)]


def test_zweiter_studiengang_wird_abgelehnt(db_mit_studiengang):
    assert not db_mit_studiengang.studiengang_speichern("BWL", "2023-01-01", 0, "Vollzeit")
    assert db_mit_studiengang.abfragen("SELECT studiengangName FROM studiengang;") == [
        ("Informatik",)
    ]


def test_semester_vorbereiten_ergaenzt_nur_fehlende(db_mit_studiengang):
    db = db_mit_studiengang
    db.manipulieren("DELETE FROM semester WHERE semesterNR IN (3, 7);")
    db.semester_vorbereiten(1)
    db.semester_vorbereiten(1)  # alle vorhanden: keine Änderung

    nummern = db.abfragen("SELECT semesterNR FROM semester ORDER BY semesterNR;")
    assert nummern == [(nr,) for nr in range(1, 13)]


def test_semester_fuer_unbekannten_studiengang_werden_protokolliert(db, caplog):
    db.semester_vorbereiten(99)
    assert db.abfragen("SELECT * FROM semester;") == []
    assert "Fehler beim Anlegen der Semester" in caplog.text


# --- Module ---


def test_modul_speichern_aktualisieren_und_loeschen(db_mit_studiengang):
    db = db_mit_studiengang
    assert db.modul_speichern(1, *MODUL)
    assert db.abfragen("SELECT * FROM modul;") == [(1, 1, *MODUL)]

    neu = ("Softwareentwicklung II", "SE2", "Abgeschlossen", 10, "2023-12-01")
    assert db.modul_aktualisieren(1, *neu)
    assert db.abfragen("SELECT * FROM modul;") == [(1, 1, *neu)]

    assert db.modul_aktualisieren(1, *neu, semester_id=4)
    assert db.abfragen("SELECT * FROM modul;") == [(1, 4, *neu)]

    assert db.modul_loeschen(1)
    assert db.abfragen("SELECT * FROM modul;") == []


@pytest.mark.parametrize("ects", [0, -5, 7])
def test_modul_mit_ungueltigen_ects_wird_abgelehnt(db_mit_studiengang, ects):
    assert not db_mit_studiengang.modul_speichern(1, "Mathe", "MA", "Offen", ects, "2023-10-01")


def test_doppeltes_kuerzel_und_unbekanntes_semester_werden_abgelehnt(db_mit_studiengang):
    db = db_mit_studiengang
    assert db.modul_speichern(1, *MODUL)
    assert not db.modul_speichern(2, *MODUL)
    assert not db.modul_speichern(13, "Mathe", "MA", "Offen", 5, "2023-10-01")
    assert db.abfragen("SELECT COUNT(*) FROM modul;") == [(1,)]


def test_loeschen_des_studiengangs_entfernt_abhaengige_daten(db_mit_studiengang):
    db = db_mit_studiengang
    db.modul_speichern(1, *MODUL)
    assert db.manipulieren("DELETE FROM studiengang;")
    assert db.abfragen("SELECT * FROM semester;") == []
    assert db.abfragen("SELECT * FROM modul;") == []


# --- Studienfortschritt ---


def test_studienfortschritt_zaehlt_module_je_status(db_mit_studiengang):
    db = db_mit_studiengang
    for nr, status in enumerate(
        ["Offen", "Offen", "Offen", "In Bearbeitung", "In Bearbeitung", "Abgeschlossen"]
    ):
        db.modul_speichern(1, f"Modul {nr}", f"M{nr}", status, 5, "2023-10-01")

    db.aktualisiere_studienfortschritt()
    (heute,) = db.abfragen("SELECT DATE('now', 'localtime');")[0]
    assert verlauf(db) == [(3, 2, 1, heute)]

    # Zweite Aktualisierung am selben Tag ändert den Eintrag, statt einen neuen anzulegen
    db.manipulieren("UPDATE modul SET modulStatus = 'Abgeschlossen' WHERE modulStatus = 'Offen';")
    db.aktualisiere_studienfortschritt()
    assert verlauf(db) == [(0, 2, 4, heute)]


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="Zeitzone nur unter Unix umstellbar")
def test_studienfortschritt_verwendet_das_lokale_datum(db, monkeypatch):
    """Früher galt das UTC-Datum: kurz nach Mitternacht wurde der Vortag überschrieben."""
    try:
        # Eine der beiden Zonen (UTC+14, UTC-12) hat immer ein anderes Datum als UTC
        for zone in ("XXX-14", "XXX+12"):
            monkeypatch.setenv("TZ", zone)
            time.tzset()
            db.manipulieren("DELETE FROM verlauf;")
            db.aktualisiere_studienfortschritt()
            assert verlauf(db)[0][3] == datetime.date.today().isoformat()
    finally:
        monkeypatch.undo()
        time.tzset()


def test_studienfortschritt_ohne_verbindung_wird_protokolliert(db, caplog):
    db.trennen()
    db.aktualisiere_studienfortschritt()
    assert "Fehler beim Aktualisieren des Studienfortschritts" in caplog.text


# --- Einstellungen ---


def test_einstellungen_aktualisieren(db_mit_studiengang):
    neu = ("BWL", "2023-04-01", 2, "TeilzeitII")
    assert db_mit_studiengang.einstellungen_verwalten("update", neu)
    assert db_mit_studiengang.abfragen("SELECT * FROM einstellungen;") == [neu]


@pytest.mark.parametrize(("aktion", "daten"), [("UPDATE", None), ("UNSINN", ("x",))])
def test_ungueltige_einstellungsaktionen(db_mit_studiengang, aktion, daten):
    assert db_mit_studiengang.einstellungen_verwalten(aktion, daten) is False
    assert db_mit_studiengang.abfragen("SELECT studiengangName FROM studiengang;") == [
        ("Informatik",)
    ]


def test_datenbank_loeschen(db, db_pfad):
    assert db_pfad.exists()
    assert db.einstellungen_verwalten("DELETE") is True
    assert not db_pfad.exists()
    assert db.verbindung is None


def test_nach_gescheitertem_loeschen_bleibt_die_datenbank_nutzbar(db_mit_studiengang, monkeypatch):
    """Früher blieb die Verbindung getrennt: Alle Ansichten waren bis zum Neustart leer."""

    def gesperrt(_pfad, missing_ok=False):
        raise PermissionError("Datei wird verwendet")

    monkeypatch.setattr(Path, "unlink", gesperrt)
    assert db_mit_studiengang.einstellungen_verwalten("DELETE") is False
    assert db_mit_studiengang.abfragen("SELECT studiengangName FROM studiengang;") == [
        ("Informatik",)
    ]
