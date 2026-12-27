"""Windrichtung als Kompass-Text über metric_format (Issue #4076).

SPEC: docs/specs/fast/kompass-metric-format-4076.md — AC-1 bis AC-3.

Die Soll-Sektoren stehen hier von Hand (kein Import aus dem Produkt als Soll):
ein Fehler im Katalog oder in der Rechnung fällt so auf, statt sich selbst zu
bestätigen. Die Kompass-Tests aus ``tests/unit/test_utils_geo.py`` sind hierher
gewandert (``utils.geo.degrees_to_compass`` ist gelöscht).
"""
from __future__ import annotations

import importlib
from datetime import datetime, timezone

import pytest

from app.ampel import resolve_ampel
from app.metric_catalog import get_metric
from app.models import ForecastDataPoint, SegmentWeatherSummary, ThunderLevel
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


# ------------------------------------------------------- AC-4 (Adversary F001)
# Jeder Aufrufer reicht Sprache und Leerwert unveraendert durch: die Anzeigen
# bleiben bei den EN-Kuerzeln (auch bei deutscher Kontosprache), ``None`` ergibt
# wie vor dem Umbau keinen Anhang (``degrees_to_compass``-Vorgabe
# ``none_label=""``, Soll von Hand aus dem Stand vor #4076 notiert).

_AMPEL = resolve_ampel(None)
_WDIR = get_metric("wind_direction")
#: Von Hand: Grad -> EN-Kuerzel, das die Anzeige auch bei Sprache "de" zeigt.
_EN_FAELLE = [(45, "NE"), (90, "E"), (135, "SE")]


@pytest.mark.parametrize("grad,kuerzel", _EN_FAELLE)
def test_darstellung_kompassform_zeigt_en_kuerzel(grad, kuerzel):
    """metric_format._kompass ueber darstellung (Mail, Sprache de)."""
    from output.metric_format import darstellung
    zelle = darstellung("wind_direction", grad, stelle="email", ausgabeart="text",
                        fmt="simplified", ampel=_AMPEL, lang="de")
    assert zelle.form == "kompass" and zelle.text == kuerzel


@pytest.mark.parametrize("grad,kuerzel", _EN_FAELLE)
def test_befehlsantwort_langform_zeigt_en_kuerzel(grad, kuerzel):
    """trip_command_processor._metric_formatter (Langform, Sprache de)."""
    from services.trip_command_processor import _metric_formatter
    assert _metric_formatter(_WDIR, "de", ampel=_AMPEL)(grad) == kuerzel


@pytest.mark.parametrize("grad,kuerzel", _EN_FAELLE)
def test_befehlsantwort_kurzform_zeigt_en_kuerzel(grad, kuerzel):
    """trip_command_processor._kurzform_wert (Kurzform)."""
    from services.trip_command_processor import _kurzform_wert
    assert _kurzform_wert(_WDIR, grad) == kuerzel


@pytest.mark.parametrize("grad,kuerzel", _EN_FAELLE)
def test_mailzelle_windrichtung_zeigt_en_kuerzel(grad, kuerzel):
    """email.helpers.fmt_val, Spalte wind_dir im Einfach-Modus."""
    from output.renderers.email.helpers import fmt_val
    assert fmt_val("wind_dir", grad, ampel=_AMPEL, lang="de",
                   format_modes={"wind_dir": "simplified"}) == kuerzel


@pytest.mark.parametrize("html", [False, True])
@pytest.mark.parametrize("grad,kuerzel", [*_EN_FAELLE, (None, None)])
def test_mailzelle_wind_haengt_richtung_an(html, grad, kuerzel):
    """email.helpers.fmt_val, Wind-Zelle mit verschmolzener Richtung
    (Klartext und Ampelpunkt); None haengt nichts an."""
    from output.renderers.email.helpers import fmt_val
    row = {"_wind_dir_deg": grad, "_wind_unerwuenscht_kmh": None}
    text = fmt_val("wind", 20, ampel=_AMPEL, lang="de", html=html, row=row,
                   indicator_keys={"wind"} if html else None)
    if kuerzel is None:
        assert text.rstrip() == text and not text.endswith((" -", " –"))
        assert text == fmt_val("wind", 20, ampel=_AMPEL, lang="de", html=html, row={},
                               indicator_keys={"wind"} if html else None)
    else:
        assert text.endswith(f" {kuerzel}")


@pytest.mark.parametrize("html", [False, True])
@pytest.mark.parametrize("grad,soll", [(45, "20 NE"), (90, "20 E"), (135, "20 SE"),
                                       (None, "20")])
def test_orte_stundenzelle_wind_haengt_richtung_an(html, grad, soll):
    """email.compare_html.hour_cell_texts (Orte-Mail/Telegram, Sprache de)."""
    from output.renderers.email.compare_html import (
        _visible_hour_metrics, build_hour_metrics, hour_cell_texts,
    )
    sichtbar = _visible_hour_metrics(["wind10m_kmh"], build_hour_metrics(ampel=_AMPEL))
    dp = ForecastDataPoint(ts=datetime(2026, 11, 3, 8, tzinfo=timezone.utc),
                           wind10m_kmh=20.0, wind_direction_deg=grad)
    assert hour_cell_texts(dp, sichtbar, True, lang="de", ampel=_AMPEL, html=html) == [
        ("Wind", soll)]


@pytest.mark.parametrize("grad,soll", [(45, "NE"), (90, "E"), (135, "SE"), (None, "")])
def test_ausblick_zeile_windrichtung(grad, soll):
    """email.outlook.build_outlook_row (Sprache de): Kuerzel bzw. leer."""
    from output.renderers.email.outlook import build_outlook_row
    punkte = [ForecastDataPoint(ts=datetime(2026, 11, 3, h, tzinfo=timezone.utc),
                                t2m_c=8.0, wind10m_kmh=20.0, gust_kmh=30.0,
                                precip_1h_mm=0.0, thunder_level=ThunderLevel.NONE)
              for h in (8, 12, 16)]
    summary = SegmentWeatherSummary(wind_max_kmh=20, gust_max_kmh=30,
                                    wind_direction_avg_deg=grad)
    zeile = build_outlook_row(summary, punkte, "Di", timezone.utc, context="vergleich",
                              ampel=_AMPEL, lang="de")
    assert zeile["wind_dir"] == soll
