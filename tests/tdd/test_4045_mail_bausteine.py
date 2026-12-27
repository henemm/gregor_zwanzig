"""Issue #4045 (S6d3g, Teil von #4017/#3825): Grenzen der Mail-Bausteine
html.py / helpers.py im Katalog.

SPEC: docs/specs/fast/schwelle-mail-bausteine-4045.md

- AC-1/AC-2 (Bestand): Tabellen vom Stand VOR dem Umbau (Konfidenz-Hinweis,
  Sicht-Zelle) gegen die echten Bausteine; Stufen-Funktion neu.
- AC-3: Katalog-Daten geaendert, Ergebnis folgt.
- AC-4 prueft tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py.

Keine Mocks.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.models import ForecastDataPoint
from output.renderers.email.helpers import build_confidence_hint
from output.metric_format import fmt_val
from tests.helpers.briefing_html_sprache_fixture import TZ, _segment

JETZT = datetime(2026, 10, 29, 4, 0, tzinfo=timezone.utc)


def _hinweis(pct):
    seg = _segment()
    for dp in seg.timeseries.data:
        dp.confidence_pct = None
    seg.timeseries.data.append(ForecastDataPoint(
        ts=datetime(2026, 10, 30, 12, 0, tzinfo=timezone.utc), t2m_c=8.0, confidence_pct=pct,
    ))
    return build_confidence_hint([seg], now=JETZT, tz=TZ)


@pytest.mark.parametrize("pct,hinweis", [
    (59.9, True), (60, False), (60.1, False), (79.9, False), (80, False), (100, False),
])
def test_ac1_verlaesslichkeits_hinweis_grenze(pct, hinweis):
    assert (_hinweis(pct) is not None) is hinweis


@pytest.mark.parametrize("pct,stufe", [
    (0, "niedrig"), (59.9, "niedrig"), (60, "mittel"), (79.9, "mittel"),
    (80, "hoch"), (100, "hoch"),
])
def test_ac1_konfidenz_stufe(pct, stufe):
    from output.metric_format import konfidenz_stufe

    assert konfidenz_stufe(pct) == stufe


@pytest.mark.parametrize("meter,text", [
    (9999, "10.0"), (9949, "9.9"), (10000, "10"), (10001, "10"), (25000, "25"), (500, "0.5"),
])
def test_ac2_sicht_zelle_grenze(meter, text):
    assert fmt_val("visibility", meter, ampel={}) == text


def test_ac3_konfidenz_folgt_katalog(monkeypatch):
    import app.metric_catalog as k
    from output.metric_format import konfidenz_stufe

    assert konfidenz_stufe(70) == "mittel"
    assert _hinweis(70) is None
    monkeypatch.setitem(k.KONFIDENZ_STUFE_AB, "mittel", 75)
    assert konfidenz_stufe(70) == "niedrig"
    assert _hinweis(70) is not None


def test_ac3_sicht_folgt_katalog(monkeypatch):
    import app.metric_catalog as k

    assert fmt_val("visibility", 12000, ampel={}) == "12"
    monkeypatch.setattr(k, "SICHT_GANZE_KM_AB_M", 15000)
    assert fmt_val("visibility", 12000, ampel={}) == "12.0"
