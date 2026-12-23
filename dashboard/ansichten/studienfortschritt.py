"""
@file studienfortschritt.py
@brief Modul zur Visualisierung des Studienfortschritts.

Dieses Modul stellt eine grafische Oberfläche bereit, um den Fortschritt des Studiums
über die Zeit zu visualisieren. Die Daten werden aus der Datenbank geladen und
in einem Liniendiagramm dargestellt.

@author CHOE
@date 2025-01-31
@version 1.0
"""

from __future__ import annotations

import logging
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Any

import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

if TYPE_CHECKING:
    from dashboard.dashboard_gui import Dashboard


class Studienfortschritt(ttk.Frame):
    """
    @brief GUI-Komponente zur Darstellung des Studienfortschritts.

    Diese Klasse ermöglicht die Anzeige des Fortschritts im Studium anhand eines Diagramms.
    Die Verlaufsdaten werden aus der Datenbank geladen, verarbeitet und visualisiert.

    @extends ttk.Frame
    """

    def __init__(self, master: Dashboard) -> None:
        """
        @brief Initialisiert das Studienfortschritt-Widget.

        Erstellt die grafische Oberfläche für die Anzeige des Studienfortschritts
        und lädt die Verlaufsdaten aus der Datenbank.

        @param master Das Hauptfenster (tkinter Parent Widget).
        """
        super().__init__(master)
        self.master: Dashboard = master
        self.logger = logging.getLogger("Studienfortschritt")

        self.logger.info("📊 Studienfortschritt geladen.")
        self.erstelle_gui()
        self.lade_daten()

    def erstelle_gui(self) -> None:
        """
        @brief Erstellt die GUI-Struktur für den Studienfortschritt.

        Fügt Labels zur Anzeige der Fortschrittsinformationen hinzu.
        """
        ttk.Label(self, text="📈 Studienfortschritt", font=("Arial", 16)).pack(pady=10)

    def lade_daten(self) -> None:
        """
        @brief Lädt die Verlaufsdaten aus der Datenbank und verarbeitet sie.

        Falls keine Daten gefunden werden, wird eine Meldung an den Nutzer ausgegeben.
        """
        daten = self.master.logik.get_studienfortschritt_ansicht_daten()

        if not daten:
            messagebox.showinfo("Keine Daten", "Es sind keine Verlaufsdaten verfügbar.")
            self.logger.warning("⚠️ Keine Verlaufsdaten gefunden.")
            return

        x_werte, y_offen, y_bearbeitung, y_abgeschlossen = self.verarbeite_daten(daten)
        self.erstelle_fortschritt_diagramm(x_werte, y_offen, y_bearbeitung, y_abgeschlossen)

    def verarbeite_daten(
        self, daten: list[Any]
    ) -> tuple[list[datetime], list[int], list[int], list[int]]:
        """
        @brief Konvertiert die Rohdaten in ein geeignetes Format für die Darstellung.

        @param daten Liste mit Verlaufswerten aus der Datenbank.
        @return Ein Tupel mit Listen: (x_werte, y_offen, y_bearbeitung, y_abgeschlossen).
        """
        self.logger.info("📊 Verarbeite Verlaufsdaten für das Diagramm...")
        sortiert = sorted(daten, key=lambda eintrag: eintrag[3])  # Sortierung nach Datum

        x_werte = [datetime.strptime(eintrag[3], "%Y-%m-%d") for eintrag in sortiert]
        y_offen = [int(eintrag[0]) for eintrag in sortiert]
        y_bearbeitung = [int(eintrag[1]) for eintrag in sortiert]
        y_abgeschlossen = [int(eintrag[2]) for eintrag in sortiert]

        return x_werte, y_offen, y_bearbeitung, y_abgeschlossen

    def erstelle_fortschritt_diagramm(
        self,
        x_werte: list[Any],
        y_offen: list[int],
        y_bearbeitung: list[int],
        y_abgeschlossen: list[int],
    ) -> None:
        """
        @brief Erstellt das Diagramm für den Studienfortschritt.

        Diese Methode visualisiert die Anzahl der offenen, in Bearbeitung befindlichen
        und abgeschlossenen Module über die Zeit.

        @param x_werte Liste mit Datumseinträgen.
        @param y_offen Anzahl offener Module pro Datum.
        @param y_bearbeitung Anzahl der Module in Bearbeitung pro Datum.
        @param y_abgeschlossen Anzahl abgeschlossener Module pro Datum.
        """
        self.logger.info("📊 Erstelle Diagramm für Studienfortschritt...")

        # Figure statt pyplot: pyplot öffnet je Diagramm ein eigenes, verstecktes Fenster
        fig = Figure(figsize=(8, 5))
        ax = fig.subplots()
        for y_werte, marker, bezeichnung, farbe in (
            (y_offen, "o", "Offene Module", "red"),
            (y_bearbeitung, "s", "In Bearbeitung", "orange"),
            (y_abgeschlossen, "^", "Abgeschlossen", "green"),
        ):
            ax.plot(
                x_werte,
                y_werte,
                marker=marker,
                linestyle="-",
                label=bezeichnung,
                color=farbe,
                alpha=0.8,
            )

        # Layout
        ax.set_xlabel("Datum")
        ax.set_ylabel("Anzahl Module")
        ax.set_title("Studienfortschritt über die Zeit")
        ax.legend()
        ax.grid(True)

        # Datum formatieren
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
        tage = (x_werte[-1] - x_werte[0]).days + 1
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, tage // 10)))
        ax.tick_params(axis="x", labelrotation=45)

        # Nur ganze Zahlen auf der Y-Achse
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))

        # Diagramm einbinden
        canvas = FigureCanvasTkAgg(fig, master=self)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, pady=10)

        self.logger.info("✅ Diagramm erfolgreich erstellt und eingebunden.")
