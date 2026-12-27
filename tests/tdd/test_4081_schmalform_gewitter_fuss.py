"""Gewitter-Stufe und Tagesfuss der Telegram-Kurzform ueber metric_format (Issue #4081).

SPEC: docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md AC-2, AC-4.
Echte Modellobjekte und der echte Katalog-Scanner, kein Mock.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from app.models import ForecastDataPoint, ThunderLevel
from tests.helpers.katalog_verarbeitung_scan import (
    REPO_ROOT, VERARBEITUNG_AUSSEN, scanne_python,
)

NARROW = REPO_ROOT / "src" / "output" / "renderers" / "narrow.py"
ENTFALLEN = ("_thunder_severity", "_day_window_thunder_severity", "_tg_day_footer",
             "_SEV_TO_THUNDER_LEVEL")


def _punkt(stunde: int, stufe) -> ForecastDataPoint:
    return ForecastDataPoint(ts=datetime(2026, 7, 3, stunde), thunder_level=stufe)


# ------------------------------------------------------------------ AC-4

def test_ac4_tagesfenster_gewitter_liefert_hoechste_stufe_kanonisch():
    from output.metric_format import tagesfenster_gewitter

    punkte = [_punkt(8, ThunderLevel.NONE), _punkt(9, ThunderLevel.LOW),
              _punkt(10, ThunderLevel.HIGH), _punkt(11, None), _punkt(12, ThunderLevel.MED)]
    assert tagesfenster_gewitter(punkte) is ThunderLevel.HIGH
    # Alphabetisch waere NONE > MED > LOW > HIGH -- die kanonische Ordnung gilt.
    assert tagesfenster_gewitter([_punkt(8, ThunderLevel.NONE),
                                  _punkt(9, ThunderLevel.LOW)]) is ThunderLevel.LOW
    assert tagesfenster_gewitter([_punkt(9, ThunderLevel.MED),
                                  _punkt(10, ThunderLevel.LOW)]) is ThunderLevel.MED


def test_ac4_tagesfenster_gewitter_ohne_stufe_ist_none_stufe():
    from output.metric_format import tagesfenster_gewitter

    assert tagesfenster_gewitter([]) is ThunderLevel.NONE
    assert tagesfenster_gewitter([_punkt(8, None), _punkt(9, None)]) is ThunderLevel.NONE


# ------------------------------------------------------------------ AC-2

def test_ac2_scanner_meldet_in_narrow_hoechstens_drei_verarbeitungen():
    funde = scanne_python([NARROW])
    arten = Counter(f.art for f in funde)
    assert arten[VERARBEITUNG_AUSSEN] <= 3, [
        (f.zeile, f.auszug) for f in funde if f.art == VERARBEITUNG_AUSSEN]


def test_ac2_entfallene_funktionen_in_narrow_weder_definiert_noch_aufgerufen():
    """Der Katalog-Scanner meldet Definition, Aufruf und Verweis der
    Verarbeitungsfunktionen; keiner der verbliebenen Funde betrifft eine der
    entfallenen. Das Modul selbst traegt sie auch nicht mehr (Import)."""
    from output.renderers import narrow

    verbliebene = [f.auszug for f in scanne_python([NARROW]) if f.art == VERARBEITUNG_AUSSEN]
    assert not [z for z in verbliebene if any(n in z for n in ENTFALLEN)], verbliebene
    assert [n for n in ENTFALLEN if hasattr(narrow, n)] == []


def test_ac2_tagesfuss_kommt_aus_metric_format():
    """Der Tagesfuss der Kurzform ist dieselbe Funktion wie in metric_format --
    narrow.py traegt keine eigene Fassung mehr."""
    from output import metric_format
    from output.renderers import narrow

    assert callable(metric_format.tg_tagesfuss)
    assert not hasattr(narrow, "_tg_day_footer")
