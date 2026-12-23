"""
@file datenbank_zugriff.py
@brief Klasse zur Verwaltung des Datenbankzugriffs.

Dieses Modul stellt Funktionen für den Zugriff auf eine SQLite-Datenbank bereit.
Es umfasst das Verbinden, Trennen, Initialisieren der Tabellen sowie CRUD-Operationen.

@author CHOE
@date 2025-01-31
@version 1.0
"""

import logging
import sqlite3
from pathlib import Path
from typing import Any

import yaml

DATEN_VERZEICHNIS = Path(__file__).parent.parent / "data"
STANDARD_DB_PFAD = DATEN_VERZEICHNIS / "datenbank.db"
ANZAHL_SEMESTER = 12


class DatenbankZugriff:
    """
    @class DatenbankZugriff
    @brief Klasse für den Zugriff auf eine SQLite-Datenbank.
    """

    def __init__(self, db_pfad: str | Path | None = None) -> None:
        """
        @brief Initialisiert die Datenbankverbindung.
        @param db_pfad Optionaler Pfad zur SQLite-Datenbank.
        """
        self.db_pfad = Path(STANDARD_DB_PFAD if db_pfad is None else db_pfad)

        self.logger = logging.getLogger("DatenbankZugriff")
        self.verbindung: sqlite3.Connection | None = None

        db_verzeichnis = self.db_pfad.parent
        if not db_verzeichnis.exists():
            db_verzeichnis.mkdir(parents=True, exist_ok=True)
            self.logger.info(f"📁 Verzeichnis '{db_verzeichnis}' wurde erfolgreich erstellt.")

    def starten(self) -> bool:
        """
        @brief Startet die Datenbankverbindung und initialisiert die Tabellen.
        @return True, wenn erfolgreich gestartet, sonst False.
        """
        try:
            self.logger.info("🚀 Datenbankzugriff wird gestartet...")
            self.verbinden()
            self.initialisieren()
            self.logger.info("✅ Datenbankzugriff erfolgreich gestartet.")
            return True
        except Exception as e:
            self.logger.error(f"❌ Fehler beim Starten des Datenbankzugriffs: {e}")
            return False

    def verbinden(self) -> None:
        """
        @brief Verbindet mit der SQLite-Datenbank.
        """
        try:
            self.verbindung = sqlite3.connect(self.db_pfad)
            self.verbindung.execute("PRAGMA foreign_keys = ON;")
            self.logger.info(f"✅ Verbindung zur Datenbank '{self.db_pfad}' hergestellt.")
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler beim Verbinden mit der Datenbank: {e}")
            raise

    def trennen(self) -> None:
        """
        @brief Schließt die Verbindung zur Datenbank.
        """
        if self.verbindung:
            self.verbindung.close()
            self.verbindung = None
            self.logger.info("✅ Datenbankverbindung erfolgreich geschlossen.")

    def _aktive_verbindung(self) -> sqlite3.Connection:
        """
        @brief Gibt die offene Datenbankverbindung zurück.
        @exception sqlite3.ProgrammingError Falls keine Verbindung besteht.
        """
        if self.verbindung is None:
            raise sqlite3.ProgrammingError("Datenbankverbindung ist nicht aktiv.")
        return self.verbindung

    def initialisieren(self) -> None:
        """
        @brief Initialisiert Tabellen und Views basierend auf YAML-Definitionen.
        """
        for yaml_datei in sorted(DATEN_VERZEICHNIS.glob("*.yaml")):
            try:
                config = yaml.safe_load(yaml_datei.read_text(encoding="utf-8"))

                if "tabelle" in config:
                    self._erstelle_tabelle(config)

                if "views" in config:
                    self._erstelle_views(config["views"])

            except Exception as e:
                self.logger.error(f"❌ Fehler beim Initialisieren mit '{yaml_datei}': {e}")

    def _erstelle_views(self, views: dict[str, list[str]]) -> None:
        """
        @brief Erstellt Views basierend auf YAML-Definitionen.
        @param views Dictionary mit View-Namen und den zugehörigen SQL-Befehlen.
        """
        for view_name, view_sql_list in views.items():
            for view_sql in view_sql_list:
                try:
                    # SQLite kennt keine Kommentare mit '#', daher diese Zeilen entfernen
                    sql_ohne_kommentare = "\n".join(
                        zeile
                        for zeile in view_sql.splitlines()
                        if not zeile.strip().startswith("#")
                    )
                    self._aktive_verbindung().execute(sql_ohne_kommentare)
                    self.logger.info(f"✅ View '{view_name}' erfolgreich erstellt.")
                except sqlite3.Error as e:
                    self.logger.error(f"❌ Fehler beim Erstellen der View '{view_name}': {e}")
                    raise

    def _erstelle_tabelle(self, model: dict[str, Any]) -> None:
        """
        @brief Erstellt Tabellen basierend auf YAML-Definitionen.
        @param model Dictionary mit Tabellenname und Spalten.
        """
        tabellen_name = model["tabelle"]
        spalten_definitionen = [
            f"{spalte} {definition}" for spalte, definition in model["spalten"].items()
        ]

        sql_befehl = f"""
        CREATE TABLE IF NOT EXISTS {tabellen_name} (
            {", ".join(spalten_definitionen)}
        );
        """

        try:
            with self._aktive_verbindung() as verbindung:
                verbindung.execute(sql_befehl)
            self.logger.info(f"✅ Tabelle '{tabellen_name}' erfolgreich erstellt.")
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler beim Erstellen der Tabelle '{tabellen_name}': {e}")
            raise

    def semester_vorbereiten(self, studiengang_id: int) -> None:
        """
        @brief Stellt sicher, dass die Semester 1 - 12 für den gegebenen Studiengang existieren.

        Fehlende Semester werden in einer gemeinsamen Transaktion hinzugefügt.

        @param studiengang_id Die eindeutige ID des Studiengangs.
        """
        self.logger.info(
            f"📚 Überprüfe, ob Semester für Studiengang {studiengang_id} existieren..."
        )

        vorhandene = {
            semester_nr
            for (semester_nr,) in self.abfragen(
                "SELECT semesterNR FROM semester WHERE studiengangID = ?;", (studiengang_id,)
            )
        }
        fehlende = [nr for nr in range(1, ANZAHL_SEMESTER + 1) if nr not in vorhandene]
        if not fehlende:
            self.logger.info(
                f"✅ Alle Semester für Studiengang {studiengang_id} existieren bereits."
            )
            return

        try:
            with self._aktive_verbindung() as verbindung:
                verbindung.executemany(
                    "INSERT INTO semester (studiengangID, semesterNR, istUrlaubSemester) "
                    "VALUES (?, ?, 0);",
                    [(studiengang_id, nr) for nr in fehlende],
                )
            self.logger.info(
                f"✅ Semester {fehlende} für Studiengang {studiengang_id} hinzugefügt."
            )
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler beim Anlegen der Semester: {e}")

    def abfragen(self, sql_befehl: str, parameter: tuple[Any, ...] = ()) -> list[Any]:
        """
        @brief Führt eine SELECT-Abfrage aus und gibt die Ergebnisse zurück.
        @param sql_befehl Der auszuführende SQL-Befehl.
        @param parameter Optionale Parameter für die SQL-Abfrage.
        @return Liste der Abfrageergebnisse.
        """
        try:
            ergebnisse = self._aktive_verbindung().execute(sql_befehl, parameter).fetchall()
            self.logger.info(f"✅ Abfrage erfolgreich: {sql_befehl}")
            return ergebnisse
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler bei der Abfrage: {e}")
            raise

    def manipulieren(self, sql_befehl: str, parameter: tuple[Any, ...] = ()) -> bool:
        """
        @brief Führt eine Datenmanipulation (INSERT, UPDATE, DELETE) aus.
        @param sql_befehl Der auszuführende SQL-Befehl.
        @param parameter Optionale Parameter für die SQL-Abfrage.
        @return True, wenn erfolgreich, sonst False.
        """
        try:
            # Der Kontextmanager bestätigt die Transaktion oder rollt sie bei Fehlern zurück
            with self._aktive_verbindung() as verbindung:
                verbindung.execute(sql_befehl, parameter)
            self.logger.info(f"✅ Manipulation erfolgreich: {sql_befehl}")
            return True
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler bei der Manipulation: {e}")
            return False

    def studiengang_speichern(
        self, studiengang_name: str, startdatum: str, urlaubssemester: int, zeitmodell: str
    ) -> bool:
        """
        @brief Speichert einen neuen Studiengang in der Datenbank.

        Diese Methode speichert die Basisinformationen eines Studiengangs, einschließlich
        Name, Startdatum, Urlaubssemester und Zeitmodell in der Tabelle `studiengang`.
        Zusätzlich wird sichergestellt, dass die zugehörigen Semester erstellt werden.

        @param studiengang_name Der Name des Studiengangs.
        @param startdatum Das Startdatum des Studiengangs im Format 'YYYY-MM-DD'.
        @param urlaubssemester Die Anzahl der Urlaubssemester.
        @param zeitmodell Das Zeitmodell des Studiengangs (z.B. Vollzeit, Teilzeit).
        @return True, wenn der Studiengang erfolgreich gespeichert wurde, sonst False.
        """
        sql = """
        INSERT INTO studiengang
            (studiengangName, startDatumStudium, urlaubsSemester, zeitModell, uniqueConstraint)
        VALUES (?, ?, ?, ?, ?);
        """

        unique_constraint = 1  # Stellt sicher, dass nur ein Studiengang gespeichert wird
        daten = (studiengang_name, startdatum, urlaubssemester, zeitmodell, unique_constraint)

        self.logger.info(f"✏️ Speichern des Studiengangs: {daten}")
        erfolg = self.manipulieren(sql, daten)

        if erfolg:
            self.logger.info("✅ Studiengang erfolgreich gespeichert.")

            # Studiengang-ID abrufen, um die zugehörigen Semester vorzubereiten
            studiengang_id = self.abfragen(
                "SELECT studiengangID FROM studiengang WHERE uniqueConstraint = 1;"
            )[0][0]

            # Sicherstellen, dass die Semester für den Studiengang erstellt werden
            self.semester_vorbereiten(studiengang_id)

        return erfolg

    def modul_speichern(  # noqa: PLR0913, PLR0917 - ein Parameter je Spalte
        self,
        semester_id: int,
        modul_name: str,
        kuerzel: str,
        status: str,
        ects: int,
        startdatum: str,
    ) -> bool:
        """
        @brief Speichert ein neues Modul in der Datenbank.

        Diese Methode fügt ein neues Modul in die `modul`-Tabelle ein und ordnet es einem
        bestimmten Semester zu. Dabei werden Name, Kürzel, Status, ECTS-Punkte und das
        Startdatum des Moduls gespeichert.

        @param semester_id Die eindeutige ID des Semesters, dem das Modul zugeordnet wird.
        @param modul_name Der Name des Moduls.
        @param kuerzel Das Kürzel des Moduls (z. B. "INF101").
        @param status Der aktuelle Status ("Offen", "In Bearbeitung" oder "Abgeschlossen").
        @param ects Die Anzahl der ECTS-Punkte für das Modul.
        @param startdatum Das Startdatum des Moduls im Format 'YYYY-MM-DD'.
        @return True, wenn das Modul erfolgreich gespeichert wurde, sonst False.
        """
        sql = """
        INSERT INTO modul
            (semesterID, modulName, modulKuerzel, modulStatus, modulEctsPunkte, modulStart)
        VALUES (?, ?, ?, ?, ?, ?);
        """

        daten = (semester_id, modul_name, kuerzel, status, ects, startdatum)
        return self.manipulieren(sql, daten)

    def modul_aktualisieren(  # noqa: PLR0913, PLR0917 - ein Parameter je Spalte
        self,
        modul_id: int,
        modul_name: str,
        kuerzel: str,
        status: str,
        ects: int,
        startdatum: str,
        semester_id: int | None = None,
    ) -> bool:
        """
        @brief Aktualisiert die Daten eines bestehenden Moduls in der Datenbank.

        Diese Methode aktualisiert den Namen, das Kürzel, den Status, die ECTS-Punkte und das
        Startdatum eines vorhandenen Moduls in der `modul`-Tabelle anhand der Modul-ID.

        @param modul_id Die eindeutige ID des zu aktualisierenden Moduls.
        @param modul_name Der neue Name des Moduls.
        @param kuerzel Das neue Kürzel des Moduls (z. B. "INF101").
        @param status Der neue Status ("Offen", "In Bearbeitung" oder "Abgeschlossen").
        @param ects Die neue Anzahl der ECTS-Punkte für das Modul.
        @param startdatum Das neue Startdatum des Moduls im Format 'YYYY-MM-DD'.
        @param semester_id Das neue Semester; ohne Angabe bleibt das bisherige erhalten.
        @return True, wenn das Modul erfolgreich aktualisiert wurde, sonst False.
        """
        sql = """
        UPDATE modul
        SET modulName = ?, modulKuerzel = ?, modulStatus = ?, modulEctsPunkte = ?, modulStart = ?,
            semesterID = COALESCE(?, semesterID)
        WHERE modulID = ?;
        """

        daten = (modul_name, kuerzel, status, ects, startdatum, semester_id, modul_id)
        return self.manipulieren(sql, daten)

    def modul_loeschen(self, modul_id: int) -> bool:
        """
        @brief Löscht ein Modul aus der Datenbank.

        Diese Methode entfernt ein Modul aus der `modul`-Tabelle anhand der Modul-ID.

        @param modul_id Die eindeutige ID des zu löschenden Moduls.
        @return True, wenn das Modul erfolgreich gelöscht wurde, sonst False.
        """
        sql = "DELETE FROM modul WHERE modulID = ?;"
        return self.manipulieren(sql, (modul_id,))

    def einstellungen_verwalten(self, aktion: str, daten: tuple[Any, ...] | None = None) -> bool:
        """
        Verwaltet die Einstellungen der Datenbank (Aktualisieren oder Löschen).

        Aktionen:
        - "UPDATE": Aktualisiert die Studiengangsdaten
        - "DELETE": Löscht die gesamte Datenbank

        Parameter:
        - daten (tuple): (studiengangName, startDatumStudium, urlaubsSemester, zeitModell)
          für UPDATE
        """
        if aktion.upper() == "UPDATE":
            if not daten:
                self.logger.error("❌ Fehler: Keine Daten für das Update übergeben.")
                return False

            sql = """
            UPDATE studiengang
            SET studiengangName = ?, startDatumStudium = ?, urlaubsSemester = ?, zeitModell = ?
            WHERE uniqueConstraint = 1;
            """
            self.logger.info(f"✏️ Aktualisiere Einstellungen: {daten}")
            return self.manipulieren(sql, daten)

        if aktion.upper() == "DELETE":
            return self._datenbank_loeschen()

        self.logger.error(f"❌ Ungültige Aktion: {aktion}")
        return False

    def _datenbank_loeschen(self) -> bool:
        """
        @brief Trennt die Verbindung und löscht die Datenbankdatei.
        @return True, wenn die Datei gelöscht wurde, sonst False. Dann wird die Verbindung
            wiederhergestellt, damit die Anwendung weiter benutzbar bleibt.
        """
        try:
            self.trennen()
            self.db_pfad.unlink()
            self.logger.warning("⚠️ Datenbank erfolgreich gelöscht. Anwendung wird beendet.")
            return True
        except OSError as e:
            self.logger.error(f"❌ Fehler beim Löschen der Datenbank: {e}")
            self.starten()
            return False

    def aktualisiere_studienfortschritt(self) -> None:
        """
        @brief Aktualisiert die Studienfortschrittsdaten in der Tabelle `verlauf`.

        Diese Methode zählt die Module je Status ("Offen", "In Bearbeitung",
        "Abgeschlossen") und schreibt die Ergebnisse in den Eintrag des aktuellen Datums.
        Falls für dieses Datum noch kein Eintrag existiert, wird er erstellt.

        @note Datenbankfehler werden protokolliert und nicht weitergegeben.
        """
        sql_zaehlen = """
        SELECT
            COUNT(CASE WHEN modulStatus = 'Offen' THEN 1 END),
            COUNT(CASE WHEN modulStatus = 'In Bearbeitung' THEN 1 END),
            COUNT(CASE WHEN modulStatus = 'Abgeschlossen' THEN 1 END),
            DATE('now', 'localtime')
        FROM modul;
        """
        sql_update = """
        UPDATE verlauf
        SET modulOffen = ?, modulInBearbeitung = ?, modulAbgeschlossen = ?
        WHERE zeitpunkt = ?;
        """
        sql_insert = """
        INSERT INTO verlauf (modulOffen, modulInBearbeitung, modulAbgeschlossen, zeitpunkt)
        VALUES (?, ?, ?, ?);
        """
        try:
            self.logger.info("🔄 Aktualisiere Studienfortschritt...")
            with self._aktive_verbindung() as verbindung:
                stand = verbindung.execute(sql_zaehlen).fetchone()
                if verbindung.execute(sql_update, stand).rowcount == 0:
                    verbindung.execute(sql_insert, stand)
            self.logger.info("✅ Studienfortschritt erfolgreich aktualisiert.")
        except sqlite3.Error as e:
            self.logger.error(f"❌ Fehler beim Aktualisieren des Studienfortschritts: {e}")
