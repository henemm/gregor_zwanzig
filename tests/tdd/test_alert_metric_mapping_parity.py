"""RED test for Bug #1257: catalog metric_id → AlertMetric forward mapping.

Two vocabularies exist without a translator: the metric catalog (`gust`,
`precipitation`, `temperature`, ...) and `AlertMetric` (`wind_gust`,
`precipitation_sum`, ...). `_ALERT_METRIC_TO_CATALOG_ID` in
`src/services/weather_change_detection.py` already provides the backward
mapping (AlertMetric → tuple of catalog ids). The fix introduces an explicit,
named FORWARD mapping `catalog_id_to_alert_metrics()` (catalog id → set of
alertable AlertMetric values), computed as the inverse of
`_ALERT_METRIC_TO_CATALOG_ID`, filtered to the Go-side alertable vocabulary
(`AlertableMetrics`): wind_gust, precipitation_sum, temperature_min,
temperature_max, snow_line, thunder_level.

This test MUST fail right now with an ImportError, because
`catalog_id_to_alert_metrics` does not exist yet (TDD RED, Phase 5).

No mocks — deterministic core-layer test against the real module dict.
"""
from __future__ import annotations

from pathlib import Path

from app.models import AlertMetric
from services.weather_change_detection import (
    _ALERT_METRIC_TO_CATALOG_ID,
    _ALERTABLE_METRIC_VALUES,
    catalog_id_to_alert_metrics,
)

# Issue #2994: das alarmfaehige Vokabular wird aus der Python-Quelle (Owner)
# importiert, kein Handspiegel mehr. Go bettet die daraus generierte Datei
# internal/model/alertable_metrics.generated.json ein; deren Drift faengt
# test_generator_script_check_matches_python_source (check() prueft sie mit).


def test_gust_maps_to_wind_gust():
    assert catalog_id_to_alert_metrics()["gust"] == {"wind_gust"}


def test_precipitation_maps_to_precipitation_sum():
    assert catalog_id_to_alert_metrics()["precipitation"] == {"precipitation_sum"}


def test_thunder_maps_to_thunder_level():
    assert catalog_id_to_alert_metrics()["thunder"] == {"thunder_level"}


def test_temperature_maps_to_both_min_and_max():
    assert catalog_id_to_alert_metrics()["temperature"] == {
        "temperature_min",
        "temperature_max",
    }


def test_snowfall_limit_maps_to_snow_line():
    assert catalog_id_to_alert_metrics()["snowfall_limit"] == {"snow_line"}


def test_freezing_level_maps_to_snow_line():
    assert catalog_id_to_alert_metrics()["freezing_level"] == {"snow_line"}


def test_forward_mapping_is_exact_inverse_of_backward_mapping():
    """Drift guard: forward mapping must equal the computed inverse of
    _ALERT_METRIC_TO_CATALOG_ID, filtered to the alertable vocabulary.

    This keeps Go (AlertableMetrics) and Python (_ALERT_METRIC_TO_CATALOG_ID)
    in sync automatically — if either side changes without updating the other,
    this test fails.
    """
    expected: dict[str, set[str]] = {}
    for metric, catalog_ids in _ALERT_METRIC_TO_CATALOG_ID.items():
        if metric.value not in _ALERTABLE_METRIC_VALUES:
            continue
        for catalog_id in catalog_ids:
            expected.setdefault(catalog_id, set()).add(metric.value)

    assert catalog_id_to_alert_metrics() == expected

    # Sanity: every value produced is a real AlertMetric value in the
    # alertable vocabulary, and non-alertable metrics (e.g. CAPE, VISIBILITY,
    # FRESH_SNOW, *_CHANGE) never leak into the forward mapping.
    all_values = {v for values in catalog_id_to_alert_metrics().values() for v in values}
    assert all_values <= _ALERTABLE_METRIC_VALUES
    assert all_values == {m.value for m in AlertMetric} & _ALERTABLE_METRIC_VALUES


# ─────────────────────────────────────────────────────────────────────────────
# #4020 C2: die Frontend-Bruecke (ROUTE_CORRIDOR_CATALOG_IDS in
# corridorEditorState.ts) ist samt dem toten Route-Korridor-Baustein geloescht.
# Damit entfallen die Pruefungen ihres TS-Nachbaus. Python-Quelle, generierte
# Dateien und Go-Einbindung bleiben unten bewacht.
# ─────────────────────────────────────────────────────────────────────────────

_REPO = Path(__file__).resolve().parents[2]


# ─────────────────────────────────────────────────────────────────────────────
# Fix #1435 Etappe E5: dritte handgepflegte Kopie (Go) verschwindet.
#
# Statt einer vierten Handkopie in Go bindet `internal/model/trip.go` kuenftig
# ein generiertes Artefakt per `go:embed` ein, das
# `scripts/generate_alert_metric_mapping.py` aus `catalog_id_to_alert_metrics()`
# (der einzigen Python-Quelle) erzeugt. Das Skript existiert in Phase 5 (RED)
# noch nicht — die drei Tests unten importieren es OHNE `pytest.raises`, damit
# sie beim Ausfuehren (nicht beim Sammeln der Datei) mit
# ModuleNotFoundError scheitern: nur diese drei Tests werden rot, die
# uebrigen Tests dieser Datei bleiben unberuehrt kollektierbar. Nach der
# Implementierung (Phase 6) lauten dieselben Assertions echt gegen
# `check()` — kein Umbau der Testkoerper noetig, nur das Skript muss
# existieren.
#
# Vertrag fuer `scripts/generate_alert_metric_mapping.py` (von diesen Tests
# vorausgesetzt, Phase 6 muss ihn erfuellen):
#   - Modulfunktion `check() -> list[str]`: leere Liste = keine Abweichung,
#     sonst je Abweichung ein Text, der die betroffene Katalog-ID nennt.
#     Liest bei jedem Aufruf frisch (kein Caching ueber Modul-Import hinweg).
#   - Modul-Konstanten `MODEL_JSON_PATH` / `FRONTEND_JSON_PATH` (Path):
#     Zielpfade der zwei generierten Dateien — ueber `monkeypatch.setattr`
#     im Test umleitbar, damit AC-6 (Handbearbeitung) ohne Beruehren der
#     echten eingecheckten Dateien geprueft werden kann.
# ─────────────────────────────────────────────────────────────────────────────


def test_generator_script_check_matches_python_source():
    """AC-1: scripts/generate_alert_metric_mapping.py::check() findet KEINE

    Abweichung zwischen der frisch berechneten Python-Abbildung
    (catalog_id_to_alert_metrics()) und den beiden eingecheckten generierten
    Dateien — solange beide zueinander passen (Normalfall im Repo).

    RED (Phase 5): `scripts.generate_alert_metric_mapping` existiert noch
    nicht — der Import schlaegt beim Ausfuehren dieses Tests mit
    ModuleNotFoundError fehl.
    """
    import scripts.generate_alert_metric_mapping as gen

    diffs = gen.check()
    assert diffs == [], (
        "check() meldet eine Abweichung, obwohl Python-Quelle und beide "
        f"generierten Dateien im Repo zueinander passen sollten: {diffs}"
    )


def test_generator_script_check_reports_python_source_mutation(monkeypatch):
    """AC-2 (Mutations-Gegenprobe, PFLICHT), Fall 1: Python-Quelle geaendert,

    OHNE das Erzeuger-Skript erneut laufen zu lassen. `check()` muss die
    betroffene Katalog-ID ("gust") beim Namen nennen — kein stilles Gruen.

    RED (Phase 5): Import von `scripts.generate_alert_metric_mapping`
    schlaegt fehl, solange das Skript nicht existiert.
    """
    import scripts.generate_alert_metric_mapping as gen
    import services.weather_change_detection as wcd

    mutated = dict(wcd._ALERT_METRIC_TO_CATALOG_ID)
    del mutated[AlertMetric.WIND_GUST]
    monkeypatch.setattr(wcd, "_ALERT_METRIC_TO_CATALOG_ID", mutated)

    diffs = gen.check()
    assert diffs, (
        "check() bleibt gruen, obwohl 'gust' lokal aus "
        "_ALERT_METRIC_TO_CATALOG_ID entfernt wurde, ohne das Skript erneut "
        "laufen zu lassen — die Ratsche faengt diese Drift nicht."
    )
    assert any("gust" in d for d in diffs), (
        f"'gust' wird in keiner Abweichungs-Meldung genannt: {diffs}"
    )


def test_generator_script_check_reports_generated_file_mutation(monkeypatch, tmp_path):
    """AC-6 (Mutations-Gegenprobe, PFLICHT), Fall 2: eine generierte Datei

    wird direkt von Hand verfaelscht (Python-Quelle unveraendert). `check()`
    muss dieselbe Abweichung erkennen wie in AC-2 — der Schutz gilt
    unabhaengig von der Drift-Ursache. Arbeitet auf `tmp_path`-Kopien (per
    `monkeypatch` auf die Modul-Pfad-Konstanten umgeleitet), damit die echten
    eingecheckten Dateien unangetastet bleiben.

    RED (Phase 5): Import von `scripts.generate_alert_metric_mapping`
    schlaegt fehl, solange das Skript nicht existiert.
    """
    import json

    import scripts.generate_alert_metric_mapping as gen

    correct = {
        cid: sorted(metrics) for cid, metrics in catalog_id_to_alert_metrics().items()
    }
    mutated = dict(correct)
    del mutated["gust"]

    model_path = tmp_path / "alert_metric_mapping.generated.json"
    frontend_path = tmp_path / "alertMetricMapping.generated.json"
    model_path.write_text(json.dumps(mutated, indent=2) + "\n", encoding="utf-8")
    frontend_path.write_text(json.dumps(correct, indent=2) + "\n", encoding="utf-8")

    monkeypatch.setattr(gen, "MODEL_JSON_PATH", model_path)
    monkeypatch.setattr(gen, "FRONTEND_JSON_PATH", frontend_path)

    diffs = gen.check()
    assert diffs, (
        "check() bleibt gruen, obwohl die generierte Datei von Hand um "
        "'gust' verkuerzt wurde, waehrend die Python-Quelle unveraendert "
        "ist — die Ratsche faengt Handbearbeitung nicht."
    )
    assert any("gust" in d for d in diffs), (
        f"'gust' wird in keiner Abweichungs-Meldung genannt: {diffs}"
    )


def test_go_and_python_comments_describe_the_generated_artifact_mechanism():
    # doc-compliance-test
    """AC-8: Die Kommentare in trip.go und weather_change_detection.py
    beschreiben den tatsaechlichen Mechanismus (generiertes, eingebettetes
    Artefakt + Ratchet-Test) korrekt, statt fälschlich zu behaupten, der
    bestehende Test decke die Go-Kopie inhaltlich ab bzw. Go rufe die
    Python-Funktion direkt auf.

    Reiner Doku-Compliance-Test (Datei-Inhalts-Assertion) — kein
    Verhaltensnachweis.
    """
    go_src = (
        _REPO / "internal" / "model" / "trip.go"
    ).read_text(encoding="utf-8")
    assert "go:embed" in go_src and "mustParseAlertMetricMapping" in go_src, (
        "trip.go beschreibt den go:embed-Mechanismus nicht (mehr) — "
        "catalogIDToAlertMetrics sollte aus der eingebetteten generierten "
        "Datei geparst werden."
    )
    assert "kept in sync via\n// tests/tdd/test_alert_metric_mapping_parity.py" not in go_src, (
        "trip.go behauptet weiterhin, der Paritaetstest halte die Go-Kopie "
        "inhaltlich synchron — das stimmt seit E5 nicht mehr, es gibt keine "
        "Go-Handkopie mehr, die driften koennte."
    )

    py_src = (
        _REPO / "src" / "services" / "weather_change_detection.py"
    ).read_text(encoding="utf-8")
    assert "Go ruft sie NICHT zur Laufzeit auf" in py_src, (
        "weather_change_detection.py::catalog_id_to_alert_metrics() erklaert "
        "nicht (mehr), dass Go diese Funktion nicht direkt aufruft, sondern "
        "eine generierte, eingebettete Kopie ihrer Ausgabe nutzt."
    )
