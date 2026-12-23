"""Tests des Verlaufsdiagramms."""

import tkinter as tk

import pytest
from matplotlib.dates import num2date

from dashboard.ansicht_enum import AnsichtTyp
from dashboard.ansichten import studienfortschritt
from tests.gui_hilfen import alle


@pytest.fixture
def diagramme(monkeypatch):
    """Zeichnet die eingebetteten Diagramme auf."""
    figuren = []

    class Aufzeichnung(studienfortschritt.FigureCanvasTkAgg):
        def __init__(self, figure, master):
            super().__init__(figure, master=master)
            figuren.append(figure)

    monkeypatch.setattr(studienfortschritt, "FigureCanvasTkAgg", Aufzeichnung)
    return figuren


def verlauf_anlegen(app, *eintraege):
    for eintrag in eintraege:
        assert app.logik.datenbank.manipulieren(
            "INSERT INTO verlauf (modulOffen, modulInBearbeitung, modulAbgeschlossen, zeitpunkt)"
            " VALUES (?, ?, ?, ?);",
            eintrag,
        )


def test_ohne_verlauf_erscheint_ein_hinweis(app, dialoge, diagramme):
    app.ansicht_wechseln(AnsichtTyp.STUDIENFORTSCHRITT)
    assert dialoge.meldungen == [
        ("showinfo", "Keine Daten", "Es sind keine Verlaufsdaten verfügbar.")
    ]
    assert diagramme == []


def test_diagramm_zeigt_den_verlauf_nach_datum_sortiert(app, dialoge, diagramme):
    verlauf_anlegen(app, (1, 2, 3, "2024-01-03"), (4, 1, 0, "2024-01-01"), (3, 1, 1, "2024-01-02"))
    app.ansicht_wechseln(AnsichtTyp.STUDIENFORTSCHRITT)
    app.update()

    (figur,) = diagramme
    (achse,) = figur.axes
    kurven = {linie.get_label(): list(linie.get_ydata()) for linie in achse.lines}
    assert kurven == {
        "Offene Module": [4, 3, 1],
        "In Bearbeitung": [1, 1, 2],
        "Abgeschlossen": [0, 1, 3],
    }
    tage = [tag.strftime("%Y-%m-%d") for tag in achse.lines[0].get_xdata()]
    assert tage == ["2024-01-01", "2024-01-02", "2024-01-03"]
    assert achse.get_title() == "Studienfortschritt über die Zeit"
    assert any(leinwand.winfo_ismapped() for leinwand in alle(app.aktuelle_ansicht, tk.Canvas))
    assert dialoge.meldungen == []


def test_lange_zeitraeume_bleiben_lesbar(app, diagramme):
    """Der Abstand richtet sich nach dem Zeitraum; früher hier: eine Beschriftung je Tag."""
    verlauf_anlegen(app, (4, 0, 0, "2022-10-01"), (2, 1, 1, "2023-10-01"), (0, 0, 4, "2025-10-01"))
    app.ansicht_wechseln(AnsichtTyp.STUDIENFORTSCHRITT)

    beschriftungen = diagramme[0].axes[0].get_xticks()
    assert 5 <= len(beschriftungen) <= 15
    assert num2date(beschriftungen[0]).year == 2022


def test_modul_anlegen_erscheint_im_diagramm(app, diagramme):
    app.logik.set_moduluebersicht_ansicht_daten(
        "INSERT", (1, "Mathe", "MA", "Offen", 5, "2023-10-01")
    )
    app.ansicht_wechseln(AnsichtTyp.STUDIENFORTSCHRITT)
    assert [list(linie.get_ydata()) for linie in diagramme[0].axes[0].lines] == [[1], [0], [0]]
