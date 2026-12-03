"""TDD RED: #3703 (Hinweis-Sprache Telegram) und #3707 (Zahlformat "-0°C" / "131 °").

Kern-Schicht, deterministisch, ohne Netz, kein Mock. Echte Renderer/Formatierer.
Spec: docs/specs/modules/fix_3703_3707_telegram_format.md
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from i18n import t

ROOT = Path(__file__).resolve().parents[2]
HINT_KEY = "mail.hinweis.warnungen_nicht_abrufbar.text"


# ---------------------------------------------------------------------------
# Telegram-Trip-Renderer (AC-1, AC-2)
# ---------------------------------------------------------------------------

def _telegram_text(*, lang: str, unavailable: bool = False, outlook_state=None) -> str:
    from output.renderers.narrow import render_telegram_bubbles
    from tests.helpers import telegram_briefing_fixture as fx

    seg = fx._segment(1, (0.0, 8.4), (7, 12), [])
    seg.official_alerts_unavailable = unavailable
    bubbles = render_telegram_bubbles(
        segments=[seg], seg_tables=[fx._rows(range(7, 13))], dc=fx._display_config(),
        report_type="morning", tz=fx.TZ, trip_name=fx.TRIP_NAME, lang=lang,
        outlook_state=outlook_state, outlook_horizon_days=7,
    )
    return "\n".join(b.text for b in bubbles)


def test_ac1_telegram_en_hinweis_nicht_abrufbar_englisch():
    """GIVEN EN-Konto, Segment mit official_alerts_unavailable=True
    WHEN die Telegram-Trip-Nachricht gerendert wird
    THEN steht der EN-Katalogtext darin und nicht der deutsche."""
    text = _telegram_text(lang="en", unavailable=True)
    assert t(HINT_KEY, "en") in text, f"EN-Hinweis fehlt:\n{text}"
    assert t(HINT_KEY, "de") not in text, f"Deutscher Hinweis in EN-Nachricht:\n{text}"


def test_ac1_gegenprobe_telegram_de_bleibt_deutsch():
    """GIVEN DE-Konto, unavailable WHEN gerendert THEN deutscher Hinweis."""
    text = _telegram_text(lang="de", unavailable=True)
    assert t(HINT_KEY, "de") in text, text


def test_ac2_telegram_en_ausblick_unavailable_englisch():
    """GIVEN EN-Konto, Ausblick-Zustand UNAVAILABLE, kein multi_day_trend
    WHEN gerendert THEN englischer Ausblick-Hinweis, kein deutscher."""
    from output.renderers.email.outlook_state_hint import (
        OutlookState, render_outlook_state_plain,
    )
    text = _telegram_text(lang="en", outlook_state=OutlookState.UNAVAILABLE)
    en = render_outlook_state_plain(OutlookState.UNAVAILABLE, 7, lang="en")
    de = render_outlook_state_plain(OutlookState.UNAVAILABLE, 7, lang="de")
    assert en != de
    assert en in text, f"EN-Ausblick-Hinweis fehlt:\n{text}"
    assert de not in text, f"Deutscher Ausblick-Hinweis in EN-Nachricht:\n{text}"


def test_ac2_gegenprobe_telegram_de_ausblick_deutsch():
    """GIVEN DE-Konto, UNAVAILABLE WHEN gerendert THEN deutscher Hinweis."""
    from output.renderers.email.outlook_state_hint import (
        OutlookState, render_outlook_state_plain,
    )
    text = _telegram_text(lang="de", outlook_state=OutlookState.UNAVAILABLE)
    assert render_outlook_state_plain(OutlookState.UNAVAILABLE, 7, lang="de") in text


# ---------------------------------------------------------------------------
# format_value (AC-3, AC-4)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert,erwartet", [
    (-0.3, "0°C"), (-0.5, "0°C"), (-0.6, "-1°C"), (0.0, "0°C"), (-0.0, "0°C"),
])
def test_ac3_format_value_temperatur_keine_negative_null(wert, erwartet):
    """GIVEN Temperatur knapp unter 0 WHEN format_value THEN "0°C", nie "-0°C";
    -0.6 bleibt "-1°C"."""
    from output.metric_format import format_value
    assert format_value("temperature", wert) == erwartet


def test_ac3_orte_formatierer_temp_max_keine_negative_null():
    """GIVEN Orte-Vergleich-Formatierer temp_max (comparison._PLAIN_FMT, Pfad von
    Orte-Telegram/Klartext) WHEN -0.3 THEN kein "-0"."""
    from output.renderers.comparison import _PLAIN_FMT
    assert _PLAIN_FMT["temp_max"](-0.3) == "0°C"
    assert _PLAIN_FMT["temp_max"](-0.6) == "-1°C"


def test_ac4_format_value_windrichtung_ohne_leerzeichen():
    """GIVEN Windrichtung 131 Grad (Roh) WHEN format_value THEN "131°"."""
    from output.metric_format import format_value
    assert format_value("wind_direction", 131) == "131°"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_einfach_form_bleibt_himmelsrichtung(lang):
    """GIVEN Windrichtung 131 im Modus Einfach WHEN darstellung THEN
    Himmelsrichtung ohne Ziffer (unveraendert)."""
    from app.ampel import resolve_ampel
    from output.metric_format import darstellung
    zelle = darstellung("wind_direction", 131, stelle="email", ausgabeart="text",
                        fmt="simplified", ampel=resolve_ampel(None), lang=lang)
    assert zelle.text and not re.search(r"\d", zelle.text), zelle.text


# ---------------------------------------------------------------------------
# Nebenstellen (AC-5)
# ---------------------------------------------------------------------------

def test_ac5_outlook_tabelle_kein_minus_null():
    """GIVEN Ausblick-Etappe mit temp_lo=-0.3/temp_hi=-0.3
    WHEN render_outlook_table (outlook.py:252-253) THEN kein "-0°" im HTML."""
    from app.ampel import resolve_ampel
    from output.renderers.email.outlook import render_outlook_table
    row = {"weekday": "Mo", "temp_lo": -0.3, "temp_hi": -0.3, "precip_mm": 0.0,
           "wind_kmh": 10.0, "rain_probability_pct": 10, "thunder": "NONE"}
    html = render_outlook_table([row], show_acc=False, ampel=resolve_ampel(None))
    assert "-0°" not in html and "-0<" not in html, html


def test_ac5_compare_html_fmt_deg_kein_minus_null():
    """GIVEN compare_html._fmt_deg (Zeile 192, Formatierer fuer temperature/
    wind_chill der Vergleichs-HTML-Tabelle) WHEN -0.3 THEN "0°"."""
    from output.renderers.email.compare_html import _fmt_deg
    assert "-0" not in _fmt_deg(-0.3), _fmt_deg(-0.3)


def test_ac5_befehl_tagesaggregat_kein_minus_null():
    """GIVEN Tages-Aggregat mit temp_min/temp_max=-0.3
    WHEN TripCommandProcessor._fmt_day_agg (trip_command_processor.py:2492-2493)
    THEN kein "-0" in der Antwort."""
    from services.trip_command_processor import TripCommandProcessor
    agg = {"temp_max": -0.3, "temp_min": -0.3, "wind_max": 10.0, "thunder": None,
           "precip": 0.0, "pop": None, "hail_flag": None, "thunder_signals": []}
    text = TripCommandProcessor()._fmt_day_agg(agg, "Heute")
    assert "-0" not in text, text


def test_ac5_befehl_timeline_kein_minus_null():
    """GIVEN Timeline-Wegpunkt mit temp_min_c/temp_max_c=-0.3
    WHEN TripCommandProcessor._fmt_timeline (trip_command_processor.py:2645-2646)
    THEN kein "-0" in der Antwort."""
    from app.models import SegmentWeatherSummary, ThunderLevel
    from services.trip_command_processor import TripCommandProcessor
    from services.weather_extractor import TimelinePoint, TimelineResult
    tz = ZoneInfo("Europe/Berlin")
    tag = date(2026, 7, 11)
    metrics = SegmentWeatherSummary(
        temp_min_c=-0.3, temp_max_c=-0.3, temp_avg_c=-0.3, wind_max_kmh=10.0,
        gust_max_kmh=20.0, precip_sum_mm=0.0, cloud_avg_pct=30, humidity_avg_pct=55,
        thunder_level_max=ThunderLevel.NONE, wind_chill_min_c=-1.0,
    )
    pt = TimelinePoint(arrival_time=datetime(2026, 7, 11, 8, 0, tzinfo=timezone.utc),
                       elevation_m=1200.0, label="P1", metrics=metrics)
    tl = TimelineResult(trip_id="x", target_date=tag, points=[pt], available=True)
    text = TripCommandProcessor()._fmt_timeline(tl, tag, "Test", "heute", tz)
    assert "-0" not in text, text


@pytest.mark.parametrize("wert,dezimalen,einheit,erwartet", [
    (-0.3, 0, "°C", "0°C"),
    (131, 0, "°", "131°"),
])
def test_ac5_compare_html_fmt_metric_ohne_minus_null(wert, dezimalen, einheit, erwartet):
    """GIVEN compare_html._fmt_metric (Zahlzellen der Vergleichs-HTML-Uebersicht)
    WHEN -0.3 °C bzw. 131 ° THEN "0°C" (kein "-0") bzw. "131°"."""
    from output.renderers.email.compare_html import _fmt_metric
    assert _fmt_metric(wert, dezimalen, einheit) == erwartet


def test_ac5_compare_html_uebersichtszeile_temperatur_kein_minus_null():
    """GIVEN Ortsvergleich mit temp_max=-0.3 an einem Ort
    WHEN die Uebersichtszeile "Temperatur Maximum" der Vergleichs-HTML-Mail
    gerendert wird (_render_overview_row -> _fmt_metric, wo die Zusicherung WIRKT)
    THEN steht ">0°C<" in der Zelle und nirgends "-0"."""
    from app.ampel import resolve_ampel
    from app.user import LocationResult, SavedLocation
    from output.renderers.email.compare_html import (
        _render_overview_row, build_cv2_metrics, derive_row_labels,
    )
    zeilen = derive_row_labels(build_cv2_metrics(ampel=resolve_ampel(None)), "long")
    m = next(z for z in zeilen if z["key"] == "temp_max")
    loc = LocationResult(
        location=SavedLocation(id="o1", name="Ort", lat=42.0, lon=9.0, elevation_m=1000),
        temp_max=-0.3,
    )
    html = _render_overview_row(m, [loc])
    assert ">0°C<" in html, html
    assert "-0" not in html, html


def test_ac5_stundenabruf_temperatur_kein_minus_null():
    """GIVEN Trip-Snapshot, alle Stundenpunkte t2m_c=-0.3
    WHEN der Nutzer per Telegram die Stundenuebersicht abruft
    (### dd_hours_today -> _handle_hours_drilldown, Temperatur-Spalte)
    THEN steht "0°C" in der Antwort und nirgends "-0"."""
    from tests.helpers.adhoc_metrik_fixtures import (
        lege_trip_an, sende, standard_felder, stundenzeilen,
    )

    def knapp_unter_null(i: int) -> dict:
        return {**standard_felder(i), "t2m_c": -0.3}

    fix = lege_trip_an("3707", knapp_unter_null)
    result = sende(fix, "### dd_hours_today", channel="telegram")
    body = result.confirmation_body
    assert result.success is True, body
    assert len(stundenzeilen(body)) >= 6, body
    assert "-0" not in body, body
    assert "0°C" in body, body


# ---------------------------------------------------------------------------
# Validator (AC-6)
# ---------------------------------------------------------------------------

def _validator_modul():
    pfad = ROOT / ".claude" / "hooks" / "email_spec_validator.py"
    spec = importlib.util.spec_from_file_location("email_spec_validator_3707", pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _windrichtung_regel(mod, lang="de"):
    from app.metric_catalog import get_metric
    label = get_metric("wind_direction").label(lang)
    return mod.overview_metric_checks(lang)[label][0]


def test_ac6_validator_akzeptiert_windrichtung_ohne_leerzeichen():
    """GIVEN die Windrichtungs-Regel aus overview_metric_checks (Tabelle
    _OVERVIEW_METRIC_SPEC) WHEN "131°" geprueft wird THEN akzeptiert."""
    regel = _windrichtung_regel(_validator_modul())
    assert regel.match("131°"), f"Regel {regel.pattern!r} lehnt '131°' ab"


def test_ac6_validator_lehnt_alte_form_mit_leerzeichen_ab():
    """GIVEN dieselbe Regel WHEN "131 °" THEN abgelehnt (Negativprobe)."""
    regel = _windrichtung_regel(_validator_modul())
    assert not regel.match("131 °"), f"Regel {regel.pattern!r} akzeptiert '131 °'"
