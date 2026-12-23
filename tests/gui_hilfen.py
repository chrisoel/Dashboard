"""Hilfen, um die Oberfläche wie ein Nutzer zu bedienen und auszulesen."""

import tkinter as tk
from tkinter import ttk


class Dialoge:
    """Zeichnet Meldungsfenster auf und beantwortet Rückfragen."""

    def __init__(self):
        self.meldungen = []
        self.antwort = True

    def melder(self, art):
        return lambda titel, text: self.meldungen.append((art, titel, text))

    def fragen(self, titel, text):
        self.meldungen.append(("askyesno", titel, text))
        return self.antwort

    @property
    def arten(self):
        return [art for art, _, _ in self.meldungen]

    @property
    def letzter_text(self):
        return self.meldungen[-1][2]


def alle(wurzel, klasse):
    """Alle Widgets der Klasse unterhalb von wurzel."""
    gefunden = []
    for kind in wurzel.winfo_children():
        if isinstance(kind, klasse):
            gefunden.append(kind)
        gefunden += alle(kind, klasse)
    return gefunden


def texte(wurzel):
    return [str(label.cget("text")) for label in alle(wurzel, ttk.Label)]


def klicke(wurzel, text):
    """Löst die Schaltfläche aus, deren Beschriftung text enthält."""
    treffer = [b for b in alle(wurzel, ttk.Button) if text in str(b.cget("text"))]
    assert len(treffer) == 1, f"{len(treffer)} Schaltflächen mit '{text}'"
    treffer[0].invoke()


def popups(ansicht):
    return [kind for kind in ansicht.winfo_children() if isinstance(kind, tk.Toplevel)]
