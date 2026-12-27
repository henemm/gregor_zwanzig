"""Windrichtung als Kompass-Text über metric_format (Issue #4076).

SPEC: docs/specs/fast/kompass-metric-format-4076.md — AC-1 bis AC-3.

Die Soll-Sektoren stehen hier von Hand (kein Import aus dem Produkt als Soll):
ein Fehler im Katalog oder in der Rechnung fällt so auf, statt sich selbst zu
bestätigen. Die Kompass-Tests aus ``tests/unit/test_utils_geo.py`` sind hierher
gewandert (``utils.geo.degrees_to_compass`` ist gelöscht).
"""
from __future__ import annotations

import importlib

import pytest

from output.metric_format import himmelsrichtung
from tests.helpers.katalog_verarbeitung_scan import (
    REPO_ROOT, VERARBEITUNG_AUSSEN, lade_ausnahmen, scanne_alles, scanne_python,
    vergleiche,
)
from tests.unit.test_ein_katalog_eine_verarbeitung_ratsche import HOECHSTSTAND

#: Von Hand: Sektor 0..7 im Uhrzeigersinn ab Nord, je 45 Grad.
HAND_EN = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
HAND_DE = ("N", "NO", "O", "SO", "S", "SW", "W", "NW")


def _hand_sektor(grad: float) -> int:
    """Handregel: ganze Grad (abgeschnitten), mod 360, auf 45er-Sektor gerundet."""
    g = int(grad) % 360
    return round(g / 45) % 8


# ------------------------------------------------------------------ AC-1

@pytest.mark.parametrize("lang,tabelle", [("en", HAND_EN), ("de", HAND_DE)])
def test_ganze_grad_von_minus_360_bis_720_treffen_den_handsektor(lang, tabelle):
    falsch = [(g, himmelsrichtung(g, lang=lang), tabelle[_hand_sektor(g)])
              for g in range(-360, 721)
              if himmelsrichtung(g, lang=lang) != tabelle[_hand_sektor(g)]]
    assert falsch == []


@pytest.mark.parametrize("grad,en,de", [
    (0, "N", "N"), (45, "NE", "NO"), (90, "E", "O"), (135, "SE", "SO"),
    (180, "S", "S"), (225, "SW", "SW"), (270, "W", "W"), (315, "NW", "NW"),
    (360, "N", "N"), (22, "N", "N"), (23, "NE", "NO"), (337.9, "NW", "NW"),
    (338, "N", "N"), (-90, "W", "W"), (-45.5, "NW", "NW"), (89.99, "E", "O"),
    (112.4, "E", "O"), (113.0, "SE", "SO"), (719.5, "N", "N"), (202.7, "S", "S"),
])
def test_feste_stuetzpunkte_auch_kommazahlen(grad, en, de):
    assert himmelsrichtung(grad) == en
    assert himmelsrichtung(grad, lang="en") == en
    assert himmelsrichtung(grad, lang="de") == de


@pytest.mark.parametrize("grad", [x / 10 for x in range(-3600, 7201, 37)])
def test_kommazahlen_folgen_der_handregel(grad):
    assert himmelsrichtung(grad, lang="en") == HAND_EN[_hand_sektor(grad)]
    assert himmelsrichtung(grad, lang="de") == HAND_DE[_hand_sektor(grad)]


def test_none_liefert_leerwert():
    assert himmelsrichtung(None) == ""
    assert himmelsrichtung(None, leer="-") == "-"
    assert himmelsrichtung(None, lang="de", leer="-") == "-"


@pytest.mark.parametrize("lang", ["fr", "", "xx", "EN"])
def test_unbekannte_sprache_liefert_en(lang):
    assert [himmelsrichtung(g, lang=lang) for g in range(0, 360, 45)] == list(HAND_EN)


# ------------------------------------------------------------------ AC-2

def test_alte_definitionen_sind_geloescht():
    geo = importlib.import_module("utils.geo")
    wm = importlib.import_module("services.weather_metrics")
    assert not hasattr(geo, "degrees_to_compass")
    assert not hasattr(geo, "_COMPASS_LABELS")
    assert not hasattr(wm.WeatherMetricsService, "degrees_to_compass")


def test_scan_meldet_keinen_kompass_fund_mehr():
    funde = [f for f in scanne_alles()
             if f.art == VERARBEITUNG_AUSSEN and "degrees_to_compass" in f.auszug]
    assert funde == []


# ------------------------------------------------------------------ AC-3

def test_wiedereingefuehrte_kompassfunktion_wird_erkannt_und_macht_rot(tmp_path):
    """Kopie eines echten Aufrufers mit eigener ``degrees_to_compass``."""
    rel = "src/services/windrichtung.py"
    text = (REPO_ROOT / rel).read_text(encoding="utf-8")
    text += ("\n\ndef degrees_to_compass(grad):\n"
             "    return \"NESW\"[round(grad / 90) % 4]\n\n\n"
             "RICHTUNG = degrees_to_compass(270)\n")
    ziel = tmp_path / rel
    ziel.parent.mkdir(parents=True)
    ziel.write_text(text, encoding="utf-8")
    neu = scanne_python([tmp_path / "src"], tmp_path)
    kompass = [f for f in neu
               if f.art == VERARBEITUNG_AUSSEN and "degrees_to_compass" in f.auszug]
    assert len(kompass) == 2  # Definition und Aufruf
    bestand = [f for f in scanne_alles() if f.datei != rel]
    befunde = vergleiche(bestand + neu, lade_ausnahmen(), HOECHSTSTAND)
    assert befunde and any("degrees_to_compass" in b for b in befunde)
