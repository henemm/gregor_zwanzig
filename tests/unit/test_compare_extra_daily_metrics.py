"""
Uebersichts-Matrix der Vergleichs-Mail: vier weitere Metriken werden still
verworfen (#1296, Folge zu #1285): temp_min_c, gust_max_kmh, cape_max_jkg,
freezing_level_m fehlen in FRONTEND_TO_RENDERER_METRIC_ID und haben keine
CV2_METRICS-/`_DAILY_PLAIN_ROWS`-Zeile.

Kern-Schicht, deterministisch: keine Mocks, kein Netz, kein patch(). Echte
``ForecastDataPoint``-Objekte; die Trip-Referenzwerte kommen vom echten
``WeatherMetricsService``.

SPEC: docs/specs/modules/issue_1296_compare_metrics_dropped.md

Nutzersicht-Repro: Die Auswahl wird IMMER ueber
``resolve_enabled_metrics([<Frontend-IDs>])`` gebildet — genau den Weg nimmt
die Editor-Auswahl. Geprueft wird, was der Nutzer sieht: erscheint die
Matrix-ZEILE (HTML) bzw. die Klartext-Zeile mit einem echten Wert?

Fixtures/Helfer bewusst identisch zum Vorbild
``tests/unit/test_compare_matrix_metric_selection.py`` (#1285), nur um
``cape_jkg``/``freezing_level_m`` erweitert -- die beiden Rohfelder, die dort
fehlten, weil #1285 sie nicht brauchte.
"""
from __future__ import annotations
from tests.helpers.ampel_allgemein import PRESET_ALLGEMEIN

import re
from datetime import date, datetime, timezone

from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider, ThunderLevel
from app.user import ComparisonResult, LocationResult, SavedLocation
from output.renderers.compare_metric_ids import resolve_enabled_metrics
from output.renderers.comparison import render_comparison_text
from output.renderers.email.compare_html import render_compare_html
from services.weather_metrics import WeatherMetricsService, summarize_points

TARGET_DATE = date(2026, 7, 8)


# ---------------------------------------------------------------------------
# Fixtures (identische Wetterlage wie test_compare_matrix_metric_selection.py,
# erweitert um cape_jkg/freezing_level_m)
# ---------------------------------------------------------------------------

def _dp(hour: int) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=datetime(2026, 7, 8, hour, 0, tzinfo=timezone.utc),
        t2m_c=float(8 + (hour - 9)),
        wind10m_kmh=20.0,
        wind_direction_deg=270,
        gust_kmh=25.0,
        precip_1h_mm=1.0 if 13 <= hour <= 15 else 0.0,
        cloud_total_pct=50,
        thunder_level=ThunderLevel.MED if hour in (13, 14) else ThunderLevel.NONE,
        pop_pct=70 if 13 <= hour <= 15 else 20,
        humidity_pct=65,
        uv_index=6.0 if hour == 12 else 3.0,
        visibility_m=3000 if 13 <= hour <= 15 else 20000,
        wind_chill_c=float(6 + (hour - 9)),
        # Issue #1296 (Klasse B, kein LocationResult-Feld): eine deutliche
        # Gewitter-Energie-Spitze in den beiden Gewitterstunden, eine
        # gleichmaessig steigende Nullgradgrenze -- beide Werte muessen > 0
        # sein, damit ein Test-Fehlschlag nicht durch einen zufaelligen
        # Null-Wert verdeckt wird.
        cape_jkg=800.0 if hour in (13, 14) else 100.0,
        freezing_level_m=2800 + (hour - 9) * 10,
    )


def _hourly() -> list[ForecastDataPoint]:
    return [_dp(h) for h in range(9, 18)]


def _timeseries(hourly: list[ForecastDataPoint]) -> NormalizedTimeseries:
    meta = ForecastMeta(
        provider=Provider.OPENMETEO, model="test",
        run=datetime(2026, 7, 8, 0, 0, tzinfo=timezone.utc),
        grid_res_km=1.0, interp="point_grid",
    )
    return NormalizedTimeseries(meta=meta, data=hourly)


def _location(name: str, hourly: list[ForecastDataPoint]) -> LocationResult:
    """Nur die HEUTE existierenden Tages-Felder werden gesetzt.

    ``temp_min``/``gust_max`` existieren bereits als ``LocationResult``-Feld
    (Klasse A, s. Spec Dependencies) -- reines Mapping fehlt nur in
    ``FRONTEND_TO_RENDERER_METRIC_ID``/``CV2_METRICS``. ``cape_max_jkg``/
    ``freezing_level_m`` bekommen bewusst KEIN ``LocationResult``-Feld
    (Klasse B) -- ihr Wert kommt ausschliesslich aus der Live-Ableitung
    (``_daily_summary`` -> ``summarize_points``) aus ``hourly_data``.
    """
    s = WeatherMetricsService().compute_basis_metrics(_timeseries(hourly), tz=None)
    return LocationResult(
        location=SavedLocation(id=name.lower(), name=name, lat=39.76, lon=2.71, elevation_m=200),
        score=50,
        temp_min=s.temp_min_c,
        temp_max=s.temp_max_c,
        wind_max=s.wind_max_kmh,
        gust_max=s.gust_max_kmh,
        cloud_avg=s.cloud_avg_pct,
        sunny_hours=4,
        hourly_data=hourly,
    )


def _result() -> ComparisonResult:
    hourly = _hourly()
    return ComparisonResult(
        locations=[_location("Andermatt", hourly), _location("Zermatt", hourly)],
        time_window=(0, 23),
        target_date=TARGET_DATE,
        created_at=datetime(2026, 7, 8, 4, 1),
    )


# ---------------------------------------------------------------------------
# HTML-Matrix auslesen (Label-Spalte + Wertzellen je Zeile) — identisch zum
# Vorbild.
# ---------------------------------------------------------------------------

_TAGS = re.compile(r"<[^>]+>")


def _overview_rows(html: str) -> list[dict]:
    """Zeilen der UEBERSICHT-Tabelle als {'label': str, 'cells': [str, ...]}."""
    start = html.index('data-gz="uebersicht"')
    body = html[html.index("<tbody>", start) + len("<tbody>"):html.index("</tbody>", start)]
    rows = []
    for row_html in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        cells = [
            _TAGS.sub("", c).strip()
            for c in re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.S)
        ]
        if cells:
            rows.append({"label": cells[0], "cells": cells[1:]})
    return rows


def _labels(html: str) -> list[str]:
    return [r["label"] for r in _overview_rows(html)]


def _find_row(html: str, predicate) -> dict | None:
    for row in _overview_rows(html):
        if predicate(row["label"].lower()):
            return row
    return None


_IS_TEMP_MIN = lambda l: l == "temperatur"  # noqa: E731
_IS_GUST = lambda l: l == "böen"  # noqa: E731
_IS_CAPE = lambda l: "cape" in l  # noqa: E731
# Issue #1298 (PO-Entscheid 2026-07-17): Label "Frostgrenze" -> "Nullgradgrenze"
# ueberall, nur die Anzeige -- die Daten-ID freezing_level_m bleibt unveraendert.
_IS_FREEZING = lambda l: l == "nullgradgrenze"  # noqa: E731

_EMPTY = {"—", "-", "·", ""}


def _number(cell: str) -> float | None:
    m = re.search(r"-?\d+(?:[.,]\d+)?", cell)
    return float(m.group(0).replace(",", ".")) if m else None


def _assert_row_with_values(html: str, predicate, human: str) -> dict:
    row = _find_row(html, predicate)
    assert row is not None, (
        f"{human} wurde ausgewaehlt, aber die Uebersichts-Matrix hat dafuer "
        f"keine Zeile — die Auswahl wird still verworfen. "
        f"Vorhandene Zeilen: {_labels(html)}"
    )
    assert any(c not in _EMPTY for c in row["cells"]), (
        f"{human}-Zeile vorhanden, zeigt aber fuer keinen Ort einen Wert: {row['cells']}"
    )
    return row


def _plain_value(text: str, label: str) -> str | None:
    m = re.search(rf"{re.escape(label)}:\s*(.+)", text)
    return m.group(1).strip() if m else None


# ===========================================================================
# AC-1 bis AC-4 — jede gewaehlte Metrik bekommt ihre Uebersichts-Zeile (HTML)
# ===========================================================================

def test_selected_temp_min_metric_appears_in_overview_matrix():
    """AC-1 (rot vor Fix): Nutzer waehlt Temperatur min -> keine Zeile,
    weil ``temp_min_c`` weder in ``FRONTEND_TO_RENDERER_METRIC_ID`` noch in
    ``CV2_METRICS`` steht.
    """
    result = _result()
    enabled = resolve_enabled_metrics(["temp_min_c"])

    html = render_compare_html(result, enabled_metrics=enabled, preset=PRESET_ALLGEMEIN)
    row = _assert_row_with_values(html, _IS_TEMP_MIN, "Temperatur (Minimum)")

    expected = WeatherMetricsService().compute_basis_metrics(_timeseries(_hourly()), tz=None).temp_min_c
    assert _number(row["cells"][0]) == expected, (
        f"Temp-min-Tageswert stimmt nicht mit dem Trip-Pfad-Aggregat ueberein: "
        f"{row['cells'][0]!r} != {expected}"
    )


def test_selected_gust_max_metric_appears_in_overview_matrix():
    """AC-2 (rot vor Fix): Nutzer waehlt Böen -> keine Zeile, aus demselben
    Grund wie Temp min (Klasse A, reines Mapping fehlt)."""
    result = _result()
    enabled = resolve_enabled_metrics(["gust_max_kmh"])

    html = render_compare_html(result, enabled_metrics=enabled, preset=PRESET_ALLGEMEIN)
    row = _assert_row_with_values(html, _IS_GUST, "Böen")

    expected = WeatherMetricsService().compute_basis_metrics(_timeseries(_hourly()), tz=None).gust_max_kmh
    assert _number(row["cells"][0]) == expected, (
        f"Böen-Tageswert stimmt nicht mit dem Trip-Pfad-Aggregat ueberein: "
        f"{row['cells'][0]!r} != {expected}"
    )


def test_selected_cape_metric_no_longer_appears_in_overview_matrix():
    """Issue #1585 (umgekehrt gegenueber #1296 AC-3): CAPE ist zentral nicht
    mehr waehlbar. Eine gespeicherte Auswahl mit ``cape_max_jkg`` (Bestandsdaten)
    erzeugt deshalb KEINE Uebersichtszeile mehr -- sie wird bei der Aufloesung
    verworfen und hat auch keine Renderzeile mehr in ``CV2_METRICS``."""
    result = _result()
    enabled = resolve_enabled_metrics(["cape_max_jkg"])

    html = render_compare_html(result, enabled_metrics=enabled, preset=PRESET_ALLGEMEIN)
    assert _find_row(html, _IS_CAPE) is None, (
        f"CAPE erscheint weiterhin in der Uebersichts-Matrix: {_labels(html)}"
    )


def test_selected_freezing_level_metric_appears_in_overview_matrix():
    """AC-4 (rot vor Fix): Nutzer waehlt Nullgradgrenze -> keine Zeile, aus
    demselben Grund wie CAPE (Klasse B). Label seit #1298 "Nullgradgrenze"
    (vormals "Frostgrenze", PO-Entscheid 2026-07-17)."""
    result = _result()
    enabled = resolve_enabled_metrics(["freezing_level_m"])

    html = render_compare_html(result, enabled_metrics=enabled, preset=PRESET_ALLGEMEIN)
    row = _assert_row_with_values(html, _IS_FREEZING, "Nullgradgrenze")

    # #3926: Tiefstwert des Tages (9 Uhr, 2800 m), nicht das Tagesmittel 2840 m.
    # #3902: _compute_freezing_level selbst liefert jetzt den Tiefstwert.
    assert WeatherMetricsService()._compute_freezing_level(_timeseries(_hourly())) == 2800
    assert row["cells"][0] == "2800 m", row["cells"]


# ===========================================================================
# AC-5 — summarize_points() liefert CAPE/Frostgrenze nach der Trip-Regel
# ===========================================================================

def test_summarize_points_yields_cape_and_freezing_level():
    """AC-5 (rot vor Fix): ``summarize_points()`` erweitert bisher nur um
    Regenwahrscheinlichkeit/UV (#1285) -- CAPE/Frostgrenze fehlen im
    Ergebnis (bleiben ``None``), obwohl die Rohdaten vorliegen und die
    kanonischen Trip-Regeln bereits existieren.
    """
    hourly = _hourly()
    svc = WeatherMetricsService()
    ts = _timeseries(hourly)
    expected_cape = svc._compute_cape(ts)
    expected_freezing = svc._compute_freezing_level(ts)

    # Vorbedingung: die Trip-Regeln liefern hier unterscheidbare, echte Werte
    # #3902: Nullgradgrenze = Tiefstwert (Katalog), nicht Mittel 2840.
    assert (expected_cape, expected_freezing) == (800.0, 2800)

    summary = summarize_points(hourly)

    assert summary.cape_max_jkg == expected_cape, (
        f"summarize_points() liefert cape_max_jkg={summary.cape_max_jkg} -- "
        f"Trip-Pfad-Regel _compute_cape liefert {expected_cape}."
    )
    assert summary.freezing_level_m == expected_freezing, (
        f"summarize_points() liefert freezing_level_m={summary.freezing_level_m} "
        f"-- Trip-Pfad-Regel _compute_freezing_level liefert {expected_freezing}."
    )


# ===========================================================================
# Klartext-Pendant — HTML/Text-Asymmetrie waere sonst die Folge (Purpose)
# ===========================================================================

def test_plaintext_shows_the_three_remaining_new_rows():
    """Klartext-Pendant zu AC-1 bis AC-4 (rot vor Fix): Waehlt ein Nutzer
    alle neuen Metriken, zeigt ``render_comparison_text()`` heute fuer
    KEINE eine Zeile -- weder ``_DAILY_PLAIN_ROWS`` noch direkte
    Zeilen kennen ``temp_min``/``gust_max``/``freezing_level``.

    Issue #1585: ``cape_max_jkg`` ist aus der Auswahl herausgefallen (zentral
    nicht mehr waehlbar) -- aus vier Zeilen werden drei, und die Abwesenheit
    der CAPE-Zeile wird hier ausdruecklich mitgeprueft.
    """
    result = _result()
    enabled = resolve_enabled_metrics([
        "temp_min_c", "gust_max_kmh", "cape_max_jkg", "freezing_level_m",
    ])
    text = render_comparison_text(result, enabled_metrics=enabled, preset=None)

    hourly = _hourly()
    svc = WeatherMetricsService()
    ts = _timeseries(hourly)
    basis = svc.compute_basis_metrics(ts, tz=None)
    expected_temp_min = basis.temp_min_c
    expected_gust_max = basis.gust_max_kmh

    temp_min_line = _plain_value(text, "Temperatur")
    assert temp_min_line is not None, (
        f"Klartext hat keine 'Temp min'-Zeile, obwohl temp_min_c gewaehlt "
        f"ist:\n{text}"
    )
    assert _number(temp_min_line) == expected_temp_min

    gust_line = _plain_value(text, "Böen")
    assert gust_line is not None, (
        f"Klartext hat keine 'Böen'-Zeile, obwohl gust_max_kmh gewaehlt "
        f"ist:\n{text}"
    )
    assert _number(gust_line) == expected_gust_max

    assert _plain_value(text, "Gewitterenergie (CAPE)") is None, (
        f"Klartext zeigt weiterhin eine CAPE-Zeile, obwohl CAPE zentral nicht "
        f"mehr waehlbar ist (#1585):\n{text}"
    )

    freezing_line = _plain_value(text, "Nullgradgrenze")
    assert freezing_line is not None, (
        f"Klartext hat keine 'Nullgradgrenze'-Zeile, obwohl freezing_level_m "
        f"gewaehlt ist:\n{text}"
    )
    # #3926: Tiefstwert des Tages, nicht das Tagesmittel (2840 m).
    assert _number(freezing_line) == 2800


# ===========================================================================
# AC-7 — Bestandsschutz (evtl. schon heute gruen, das ist die Absicherung)
# ===========================================================================

def test_existing_eleven_metrics_unchanged_after_fix():
    """AC-7 (Wert) + AC-5 (#1401 A2b, Beschriftung): Eine bereits gemappte
    Drei-Metriken-Auswahl bleibt nach Ergaenzung der vier neuen
    Mapping-Eintraege wertmaessig unveraendert -- weder verschwindet eine
    bestehende Zeile, noch aendert sich ihr Wert. Die Beschriftung selbst
    ist seit #1453 der ausgeschriebene deutsche Registername ("Temperatur",
    da hier nur eine Auswertung gewaehlt ist; "Bewölkung")
    -- die Werte-Zellen bleiben dabei Zeichen fuer Zeichen dieselben
    (Spec fix_1401_a2_mailtabellen.md, AC-5: "kein Wert-Regressionstest wird
    durch diese Lieferung entwertet").

    Analog ``test_unselected_new_metrics_leave_existing_matrix_unchanged``
    aus ``test_compare_matrix_metric_selection.py`` (#1285).
    """
    result = _result()
    enabled = resolve_enabled_metrics(["temp_max_c", "wind_max_kmh", "cloud_avg_pct"])

    html = render_compare_html(result, enabled_metrics=enabled, preset=PRESET_ALLGEMEIN)

    assert _labels(html) == [
        "Amtliche Warnungen", "Temperatur", "Wind", "Bewölkung",
    ], (
        "Bestehende Auswahl zeigt nicht den aus dem zentralen Register "
        f"abgeleiteten deutschen Namen (#1453): {_labels(html)}"
    )
    rows = {r["label"]: r["cells"] for r in _overview_rows(html)}
    assert rows["Temperatur"] == ["16°C", "16°C"]
    assert rows["Wind"] == ["20 km/h", "20 km/h"]
    assert rows["Bewölkung"] == ["50%", "50%"]
