"""Leerzeichen vor der Spitzenwert-Klammer im festen 3-Tages-Ausblick (#3873).

SPEC: docs/specs/modules/fix_3873_telegram_ausblick_leerzeichen.md
Echte Trip-Nachricht (``build_texts``), netzfrei, kein Mock.
"""
from __future__ import annotations

import re
from datetime import date

import pytest

from output.tokens.dto import HourlyValue
from tests.helpers.telegram_briefing_fixture import _trend, build_texts
from tests.helpers.telegram_uebersicht import ohne_pre

KOPF = {"de": "3-Tages-Ausblick", "en": "3-day outlook"}


def _hv(*paare: tuple[int, float]) -> tuple[HourlyValue, ...]:
    return tuple(HourlyValue(hour=h, value=v) for h, v in paare)


GEWITTER = {"thunder": "MED", "hourly_thunder": _hv((4, 1), (7, 2))}
REGEN = {"precip_mm": 11.0, "hourly_precip": _hv((9, 2.0), (14, 9.0))}
WIND = {"wind_kmh": 75.0, "hourly_wind": _hv((9, 45), (15, 75))}


def _zeilen(lang: str, **werte) -> list[str]:
    """Zeilen des festen Ausblicks (ohne Kopf) aus der echten Trip-Nachricht."""
    trend = _trend(date(2026, 10, 30))
    trend[0].update(werte)
    blase = [b for b in build_texts(lang=lang, multi_day_trend=trend)
             if b.startswith(KOPF[lang])]
    assert len(blase) == 1, blase
    return ohne_pre("\n".join(blase[0].splitlines()[1:])).splitlines()


@pytest.mark.parametrize("lang, soll", [
    ("de", "leicht · 4 Uhr (mittel · 7 Uhr)"),
    ("en", "light · 4:00 (medium · 7:00)"),
])
def test_ac1_gewitter_mit_leerzeichen_vor_der_klammer(lang, soll):
    """GIVEN leicht ab 4, mittel um 7 Uhr WHEN Trip-Nachricht THEN Leerzeichen."""
    text = "\n".join(_zeilen(lang, **GEWITTER))
    assert soll in text, text


@pytest.mark.parametrize("lang, regen, wind", [
    ("de", "R2.0 · 9 Uhr (9.0 · 14 Uhr)", "W45 · 9 Uhr (75 · 15 Uhr)"),
    ("en", "R2.0 · 9:00 (9.0 · 14:00)", "W45 · 9:00 (75 · 15:00)"),
])
def test_ac2_regen_und_wind_ebenso_keine_klammer_klebt(lang, regen, wind):
    """GIVEN drei Wertepaare WHEN Trip-Nachricht THEN nirgends klebt die Klammer."""
    text = "\n".join(_zeilen(lang, **GEWITTER, **REGEN, **WIND))
    assert regen in text and wind in text, text
    assert text.count(" (") == 3 and not re.search(r"\S\(", text), text


def test_ac3_umbruch_rechnet_mit_dem_leerzeichen():
    """GIVEN eine Zeile, die ohne Leerzeichen genau 56 Zeichen hat WHEN gebaut
    THEN bricht sie vor dem ganzen Regenwert um, nicht erst bei 57 Zeichen."""
    ohne_leerzeichen = "Fr 30.10.  -12.0/-10.0°C  R12.0 · 11 Uhr(119.0 · 14 Uhr)"
    assert len(ohne_leerzeichen) == 56
    zeilen = _zeilen("de", temp_lo=-12.0, temp_hi=-10.0, precip_mm=131.0,
                     hourly_precip=_hv((11, 12.0), (14, 119.0)))
    assert zeilen == ["Fr 30.10.  -12.0/-10.0°C",
                      "R12.0 · 11 Uhr (119.0 · 14 Uhr)  NW20.0  ⚡–"], zeilen


def test_etappen_vermerk_bleibt_unveraendert():
    """GIVEN ein Vermerk mit ``@h(`` im Text WHEN gebaut THEN bleibt seine
    Klammer, wie sie ist: die Regel gilt nur fuer die Werte der Tageszeile."""
    text = "\n".join(_zeilen("de", note="Pass@4(hoch)", **GEWITTER))
    assert "↳ Pass · 4 Uhr(hoch)" in text, text
