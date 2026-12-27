"""#4107 (Teil von #4019): Windrichtung in der Windspalte, eine Quelle im Katalog.

SPEC: docs/specs/fast/katalog-windzelle-eine-quelle-4107.md -- AC-1, AC-2, AC-3.

Die Tatsache "Richtung steht in der Windspalte" steht nur noch einmal im
Katalog (``in_spalte_von="wind"``); ``metric_format.in_windzelle`` leitet
daraus ab.
"""
from __future__ import annotations

import dataclasses

from app import metric_catalog
from app.metric_catalog import _METRICS, _METRICS_BY_ID, MetricDefinition
from output.metric_format import in_windzelle


def test_ac1_kein_zweites_feld_windzelle_richtung():
    felder = {f.name for f in dataclasses.fields(MetricDefinition)}
    assert "windzelle_richtung" not in felder
    assert _METRICS_BY_ID["wind_direction"].in_spalte_von == "wind"


def test_ac2_in_windzelle_genau_fuer_windrichtung():
    assert {m.id for m in _METRICS if in_windzelle(m.id)} == {"wind_direction"}
    assert in_windzelle("gibt_es_nicht") is False
    assert in_windzelle(None) is False


def test_ac3_in_windzelle_folgt_in_spalte_von(monkeypatch):
    """Ein echter Katalogeintrag, der ``in_spalte_von="wind"`` bekommt, zaehlt
    automatisch mit; verliert ``wind_direction`` die Angabe, faellt es heraus."""
    tabelle = dict(_METRICS_BY_ID)
    tabelle["gust"] = dataclasses.replace(tabelle["gust"], in_spalte_von="wind")
    tabelle["wind_direction"] = dataclasses.replace(
        tabelle["wind_direction"], in_spalte_von="")
    monkeypatch.setattr(metric_catalog, "_METRICS_BY_ID", tabelle)

    assert in_windzelle("gust") is True
    assert in_windzelle("wind_direction") is False
