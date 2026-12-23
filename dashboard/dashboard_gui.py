"""
@file dashboard_gui.py
@brief Hauptfenster der Anwendung mit Navigation und Ansichten.

Start: `python dashboard/dashboard_gui.py`
"""

import logging
import sys
import tkinter as tk
from functools import partial
from pathlib import Path
from tkinter import ttk

# Beim Start als Skript liegt nur der Ordner dashboard/ im Suchpfad
sys.path.append(str(Path(__file__).resolve().parent.parent))

from dashboard.ansicht_enum import AnsichtTyp
from dashboard.ansichten.einstellungen import Einstellungen
from dashboard.ansichten.moduluebersicht import Moduluebersicht
from dashboard.ansichten.startbildschirm import Startbildschirm
from dashboard.ansichten.studienfortschritt import Studienfortschritt
from dashboard.ansichten.zeitmanagement import Zeitmanagement
from dashboard.logik import Logik

Ansicht = Startbildschirm | Moduluebersicht | Studienfortschritt | Zeitmanagement | Einstellungen


class Dashboard(tk.Tk):
    """
    @brief Hauptfenster: verwaltet Navigation, Ansichten und die Logik-Schicht.
    """

    def __init__(self, db_pfad: str | Path | None = None) -> None:
        """
        @brief Öffnet das Fenster und startet die Logik-Schicht.
        @param db_pfad Optionaler Pfad zur SQLite-Datenbank (Standard: data/datenbank.db).
        """
        super().__init__()
        self.title("IU Dashboard")
        self.geometry("800x600")
        self.protocol("WM_DELETE_WINDOW", self.beenden)

        self.logger = logging.getLogger("Dashboard")
        self.logik = Logik(db_pfad)
        self.logik.starten()

        self.navigation: ttk.Frame | None = None
        self.aktuelle_ansicht: Ansicht | None = None

        self.ansicht_typen: dict[AnsichtTyp, type[Ansicht]] = {
            AnsichtTyp.MODULUEBERSICHT: Moduluebersicht,
            AnsichtTyp.STUDIENFORTSCHRITT: Studienfortschritt,
            AnsichtTyp.ZEITMANAGEMENT: Zeitmanagement,
            AnsichtTyp.EINSTELLUNGEN: Einstellungen,
        }

        self.logger.info("🚀 Dashboard gestartet, prüfe Studienstart...")
        self.studienstart_pruefen()

    def navigation_erstellen(self) -> None:
        """Erstellt die Navigationsleiste (ohne den Startbildschirm)."""
        if self.navigation:
            return

        self.navigation = ttk.Frame(self, width=200)
        self.navigation.pack(side=tk.LEFT, fill=tk.Y)

        for ansicht in self.ansicht_typen:
            button = ttk.Button(
                self.navigation,
                text=ansicht.value,
                command=partial(self.ansicht_wechseln, ansicht),
            )
            button.pack(fill=tk.X)

        self.logger.info("🧭 Navigationsleiste erstellt (ohne Startbildschirm).")

    def studienstart_pruefen(self) -> None:
        """Prüft, ob ein Studienstartdatum hinterlegt ist, und zwingt ggf. eine Eingabe."""
        daten = self.logik.get_startbildschirm_ansicht_daten()

        if not daten or not daten[0][1]:
            self.logger.warning("⚠️ Kein Studienstart hinterlegt. Starte Startbildschirm...")
            self.ansicht_wechseln(AnsichtTyp.STARTBILDSCHIRM)
        else:
            self.logger.info("✅ Studienstart vorhanden. Starte mit Modulübersicht...")
            self.navigation_erstellen()
            self.ansicht_wechseln(AnsichtTyp.MODULUEBERSICHT)

    def ansicht_wechseln(self, ansicht: AnsichtTyp) -> None:
        """Wechselt die Ansicht und zeigt Navigation nach Studienstart an."""
        if self.aktuelle_ansicht:
            self.ansicht_schliessen(self.aktuelle_ansicht)
            self.aktuelle_ansicht = None

        if ansicht == AnsichtTyp.MODULUEBERSICHT and not self.navigation:
            self.logger.info("🔄 Wechsel zur Modulübersicht -> Navigationsleiste aktivieren.")
            self.navigation_erstellen()

        ansicht_klasse = self.ansicht_typen.get(ansicht, Startbildschirm)
        self.aktuelle_ansicht = ansicht_klasse(self)
        self.aktuelle_ansicht.pack(fill=tk.BOTH, expand=True)

        self.logger.info(f"🔄 Wechsel zur Ansicht: {ansicht.value}")

    def ansicht_schliessen(self, ansicht: Ansicht) -> None:
        """Blendet eine Ansicht aus und gibt sie frei, sofern kein Dialog mehr offen ist."""
        ansicht.pack_forget()
        if not any(isinstance(kind, tk.Toplevel) for kind in ansicht.winfo_children()):
            ansicht.destroy()

    def beenden(self) -> None:
        """Beendet die Anwendung und trennt die Datenbankverbindung."""
        self.logger.info("⏹️ Dashboard wird beendet...")
        self.logik.beenden()
        self.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app = Dashboard()
    app.mainloop()
