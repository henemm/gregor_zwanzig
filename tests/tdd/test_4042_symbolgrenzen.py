"""Issue #4042 (S6d3d, Teil von #4017/#3825): Wetter-Emoji-Grenzen im Katalog.

SPEC: docs/specs/fast/schwelle-symbolgrenzen-4042.md

Die Grenzen von Nacht-Emoji, Tag-Emoji (Direktstrahlung) und Wettersymbol des
Altwegs standen als Zahlen in ``services/weather_metrics.py``. Sie wandern in
den Katalog, ihre Anwendung nach ``metric_format``.

- AC-1..AC-3 (Bestand): die Tabellen sind von Hand vom Stand VOR dem Umbau
  abgeschrieben und liefen dort gruen gegen den Dienst.
- ``test_*_funktion``: dieselben Faelle gegen ``metric_format`` (vor dem Umbau rot).
- AC-4: Katalog-Grenze geaendert, Ergebnis folgt (echte Funktion, Katalogdaten
  per monkeypatch ersetzt).
- AC-5 prueft tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py.

Keine Mocks.
"""
from __future__ import annotations

import pytest

# #4077: die Altwege in weather_metrics (Nacht-, DNI-Emoji, Wettersymbol des
# Dienstes) sind entfallen; die ``_bestand``-Faelle laufen jetzt ueber die
# Emoji-Kette ``metric_format.wetter_emoji`` bzw. ``wetter_symbol``.
from output.metric_format import wetter_emoji, wetter_symbol

NAN = float("nan")

NACHT = [
    (None, "🌙"), (0, "🌙"), (39, "🌙"), (39.9, "🌙"),
    (40, "🌙☁️"), (40.1, "🌙☁️"), (79, "🌙☁️"), (79.9, "🌙☁️"),
    (80, "☁️"), (80.1, "☁️"), (100, "☁️"), (NAN, "☁️"),
]

DNI = [
    (-5, "☁️"), (0, "☁️"), (0.1, "🌥️"), (1, "🌥️"),
    (119.9, "🌥️"), (120, "⛅"), (120.1, "⛅"),
    (299.9, "⛅"), (300, "🌤️"), (300.1, "🌤️"),
    (599.9, "🌤️"), (600, "☀️"), (600.1, "☀️"), (1000, "☀️"), (NAN, "☁️"),
]

# (Wolken, Niederschlag, Temperatur, Symbol)
SYMBOL = [
    # nur Wolken (kein Niederschlag)
    (None, None, None, "?"), (None, 0, 5, "?"),
    (0, None, None, "☀️"), (19.9, 0, 5, "☀️"), (20, 0, 5, "⛅"), (20.1, 0, 5, "⛅"),
    (49.9, 0, 5, "⛅"), (50, 0, 5, "🌥️"), (50.1, 0, 5, "🌥️"),
    (79.9, 0, 5, "🌥️"), (80, 0, 5, "☁️"), (80.1, 0, 5, "☁️"), (100, 0, 5, "☁️"),
    (NAN, 0, 5, "☁️"),
    # Niederschlag-Grenze 0,5 mm
    (10, 0.5, 5, "☀️"), (10, 0.49, 5, "☀️"), (10, 0.51, 5, "🌧️"),
    (None, 0.51, 5, "🌧️"), (None, 0.5, 5, "?"),
    # Frostgrenze 0 Grad bei Niederschlag
    (10, 1, 0.1, "🌧️"), (10, 1, 0, "🌧️"), (10, 1, -0.1, "❄️"),
    (10, 1, None, "🌧️"), (None, 1, -5, "❄️"),
    # kein Schnee ohne Niederschlag ueber der Grenze
    (10, 0.5, -5, "☀️"),
]


@pytest.mark.parametrize("wert,erwartet", NACHT)
def test_nacht_emoji_bestand(wert, erwartet):
    assert wetter_emoji(is_day=0, cloud_pct=wert) == erwartet


@pytest.mark.parametrize("wert,erwartet", DNI)
def test_dni_emoji_bestand(wert, erwartet):
    assert wetter_emoji(is_day=1, dni_wm2=wert) == erwartet


@pytest.mark.parametrize("wolken,precip,temp,erwartet", SYMBOL)
def test_wetter_symbol_bestand(wolken, precip, temp, erwartet):
    assert wetter_symbol(wolken, precip, temp) == erwartet


@pytest.mark.parametrize("wert,erwartet", NACHT)
def test_nacht_emoji_funktion(wert, erwartet):
    from output.metric_format import nacht_emoji

    assert nacht_emoji(wert) == erwartet


@pytest.mark.parametrize("wert,erwartet", DNI)
def test_dni_emoji_funktion(wert, erwartet):
    from output.metric_format import dni_emoji

    assert dni_emoji(wert) == erwartet


@pytest.mark.parametrize("wolken,precip,temp,erwartet", SYMBOL)
def test_wetter_symbol_funktion(wolken, precip, temp, erwartet):
    from output.metric_format import wetter_symbol

    assert wetter_symbol(wolken, precip, temp) == erwartet


def test_katalog_skalen_haben_heutige_zahlen():
    from app import metric_catalog as k

    assert k.NACHT_EMOJI_STUFEN == ((40, "🌙"), (80, "🌙☁️"), (None, "☁️"))
    assert [(g, s) for g, s, _ in k.DNI_EMOJI_STUFEN] == [
        (600, False), (300, False), (120, False), (0, True), (None, False)]
    assert k.SYMBOL_WOLKEN_STUFEN[:3] == ((20, "☀️"), (50, "⛅"), (80, "🌥️"))
    assert k.SYMBOL_NIEDERSCHLAG_UEBER_MM == 0.5
    assert k.SYMBOL_SCHNEE_UNTER_C == 0


def test_ac4_katalog_grenze_wirkt_im_dienst(monkeypatch):
    """AC-4: aendert sich die Katalog-Grenze, folgt das Ergebnis des Dienstes."""
    from app import metric_catalog as k

    assert wetter_emoji(is_day=0, cloud_pct=50) == "🌙☁️"
    monkeypatch.setattr(k, "NACHT_EMOJI_STUFEN", ((60, "🌙"), (80, "🌙☁️"), (None, "☁️")))
    assert wetter_emoji(is_day=0, cloud_pct=50) == "🌙"

    assert wetter_emoji(is_day=1, dni_wm2=200) == "⛅"
    monkeypatch.setattr(k, "DNI_EMOJI_STUFEN", (
        (600, False, "☀️"), (300, False, "🌤️"), (250, False, "⛅"),
        (0, True, "🌥️"), (None, False, "☁️")))
    assert wetter_emoji(is_day=1, dni_wm2=200) == "🌥️"

    assert wetter_symbol(30, 0, 5) == "⛅"
    monkeypatch.setattr(k, "SYMBOL_WOLKEN_STUFEN",
                        ((40, "☀️"), (50, "⛅"), (80, "🌥️"), (None, "☁️")))
    assert wetter_symbol(30, 0, 5) == "☀️"

    assert wetter_symbol(30, 1.0, 5) == "🌧️"
    monkeypatch.setattr(k, "SYMBOL_NIEDERSCHLAG_UEBER_MM", 2.0)
    assert wetter_symbol(30, 1.0, 5) == "☀️"
    monkeypatch.setattr(k, "SYMBOL_NIEDERSCHLAG_UEBER_MM", 0.5)
    monkeypatch.setattr(k, "SYMBOL_SCHNEE_UNTER_C", 3)
    assert wetter_symbol(30, 1.0, 2) == "❄️"
