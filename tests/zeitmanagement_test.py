"""Tests des Zeitmanagements: Berechnung, Anzeige und Hinweise."""

from datetime import datetime

import pytest

from dashboard.ansicht_enum import AnsichtTyp
from dashboard.ansichten import zeitmanagement
from tests.gui_hilfen import texte


@pytest.fixture
def ansicht(app, dialoge):
    app.ansicht_wechseln(AnsichtTyp.ZEITMANAGEMENT)
    dialoge.meldungen.clear()
    return app.aktuelle_ansicht


def test_ohne_abgeschlossene_module(app, dialoge):
    app.ansicht_wechseln(AnsichtTyp.ZEITMANAGEMENT)
    anzeige = texte(app.aktuelle_ansicht)
    assert "📚 Studiengang: Informatik" in anzeige
    assert "📅 Studienbeginn: 2022-10-01" in anzeige
    assert "📖 Zeitmodell: TeilzeitI" in anzeige
    assert "🎯 Erwartetes Studienende: Unbekannt (kein Fortschritt)" in anzeige
    assert dialoge.arten == ["showwarning"]
    assert "noch kein Fortschritt" in dialoge.letzter_text


def test_mit_abgeschlossenem_modul_erscheint_eine_prognose(app, dialoge, monkeypatch):
    figuren = []
    original = zeitmanagement.FigureCanvasTkAgg

    def aufzeichnen(figur, master):
        figuren.append(figur)
        return original(figur, master=master)

    monkeypatch.setattr(zeitmanagement, "FigureCanvasTkAgg", aufzeichnen)
    app.logik.set_moduluebersicht_ansicht_daten(
        "INSERT", (1, "Mathe", "MA", "Abgeschlossen", 5, "2023-10-01")
    )
    app.ansicht_wechseln(AnsichtTyp.ZEITMANAGEMENT)

    # (180 - 5) ECTS bei 1,25 je Woche = 140 Wochen ab dem 01.10.2022
    assert "🎯 Erwartetes Studienende: 07.06.2025" in texte(app.aktuelle_ansicht)
    assert "unter dem Plan" in dialoge.letzter_text
    (figur,) = figuren
    balken = [balken.get_height() for balken in figur.axes[0].patches]
    assert balken == [pytest.approx(3.515625), pytest.approx(1.25)]


def test_ohne_daten_erscheint_ein_hinweis(app, dialoge):
    app.logik.datenbank.trennen()
    app.ansicht_wechseln(AnsichtTyp.ZEITMANAGEMENT)
    assert dialoge.meldungen == [
        ("showinfo", "Keine Daten", "Es sind keine Zeitmanagement-Daten verfügbar.")
    ]


@pytest.mark.parametrize(
    ("zeitmodell", "geplant"),
    [("Vollzeit", 6.25), ("TeilzeitI", 3.515625), ("TeilzeitII", 1.5625)],
)
def test_geplante_stunden_je_zeitmodell(ansicht, zeitmodell, geplant):
    ergebnis = ansicht.berechne_studienpensum(zeitmodell, "2022-10-01", 0, 0)
    assert ergebnis == (pytest.approx(geplant), 0, None)


def test_prognose_bei_abgeschlossenem_studium(ansicht):
    _, _, ende = ansicht.berechne_studienpensum("Vollzeit", "2022-10-01", 180, 36)
    assert ende == datetime(2022, 10, 1)


@pytest.mark.parametrize(
    ("geleistet", "art", "text"),
    [
        (0, "showwarning", "noch kein Fortschritt"),
        (7.9, "showwarning", "unter dem Plan"),
        (12.1, "showinfo", "über dem geplanten Tempo"),
    ],
)
def test_hinweise_zum_lerntempo(ansicht, dialoge, geleistet, art, text):
    ansicht.pruefe_lerntempo(10, geleistet)
    assert dialoge.arten == [art]
    assert text in dialoge.letzter_text


@pytest.mark.parametrize("geleistet", [8, 10, 12])
def test_kein_hinweis_im_plan(ansicht, dialoge, geleistet):
    ansicht.pruefe_lerntempo(10, geleistet)
    assert dialoge.meldungen == []
