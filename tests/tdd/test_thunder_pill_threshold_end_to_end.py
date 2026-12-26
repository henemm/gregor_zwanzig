"""TDD -- Adversary-Befund F001/F003 (Nachbesserung zu Issue #1474b, PO-Freigabe
2026-08-04).

SPEC: docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md

Der Adversary belegte: ersetzt man in ``email/html.py``/``plain.py``/
``compact.py`` den Aufbau von ``sms_mention_thresholds`` durch ein IMMER
LEERES Dict, bleiben alle Bestandstests gruen -- keiner faehrt einen der
drei echten Renderer-Einstiege (``render_html``/``render_plain``/
``render_compact``) DURCHGEHEND mit einem konfigurierten
``MetricConfig("thunder").sms_threshold`` und prueft den erzeugten
Pillen-Text. Die bestehenden Tests (``test_thunder_mention_threshold_shared.py``,
``test_thunder_mail_prosa_low_binding.py``) rufen ausschliesslich die interne
Helferfunktion ``_pill_for_metric()`` direkt auf und uebergeben die Schwelle
von Hand -- sie beweisen nicht, dass ``render_plain()`` sie aus
``dc.metrics`` HERAUSLIEST und weiterreicht.

F003 (Runde 3/4): der erste Fix deckte NUR ``render_plain()`` ab --
``render_html()`` und ``render_compact()`` blieben strukturell identisch
verdrahtet, aber ungeprueft (Mutation an genau dieser Stelle blieb
unentdeckt). Dieser Test parametrisiert deshalb ueber alle DREI echten
Renderer-Einstiege, damit ein kuenftiger vierter Renderer nicht wieder
vergessen wird -- fachlich derselbe Nachweis, aber je Ausgabeform in der
passenden Form geprueft (HTML-Markup vs. Klartext vs. Kompaktform bleiben
unterschiedliche Zeichenketten, der Wortlaut "Gewitter ab" bleibt aber in
allen drei Formen unveraendert, da ``pill_html()`` (html.escape) und
``_ascii()`` (compact) keinen der beiden Woerter veraendern).

Seit #4023 ist ``MetricConfig.sms_threshold`` entfernt: die Schwelle steht
nur noch als gespeichertes JSON im Metrik-Eintrag und geht durch den echten
Loader (``_parse_display_config``), der sie verwirft.

Keine Mocks -- echte ``ForecastDataPoint``-Stundenreihe, echte
``UnifiedWeatherDisplayConfig``, echte ``render_html``/``render_plain``/
``render_compact``-Aufrufe.
"""
from __future__ import annotations

import re
import dataclasses
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.metric_catalog import build_default_display_config
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TripSegment,
)

_TZ = ZoneInfo("Europe/Berlin")

# #1493: der Uhrzeit-Satz der Gewitter-Pille traegt seit Issue #1493 das
# Stufenwort ("Gewitter mittel ab 14:00 · staerkste 18:00"). Abwesenheit
# wird deshalb gegen dieses MUSTER geprueft -- die alte Zeichenkette
# "Gewitter ab" ist heute auch im Positivfall abwesend und als
# Negativ-Assertion damit blind.
_UHRZEIT_SATZ_RE = re.compile(r"Gewitter (?:leicht|mittel|hoch) ab \d{2}:00")
_MED_HOUR_UTC = 12  # 14:00 lokal (CEST, UTC+2) -- innerhalb des Tagesfensters 04-19


def _dp(hour_utc: int, thunder: ThunderLevel) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=datetime(2026, 8, 3, hour_utc, 0, tzinfo=timezone.utc),
        t2m_c=15.0, wind10m_kmh=5.0, gust_kmh=10.0, precip_1h_mm=0.0,
        cloud_total_pct=50, thunder_level=thunder, humidity_pct=55,
    )


def _segment_reaching_med() -> SegmentWeatherData:
    """Ein-Segment-Etappe mit voller 24h-Stundenreihe, die genau eine
    Stunde ThunderLevel.MED erreicht (nie HIGH) -- Ordinal 2."""
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=42.0, lon=9.0, elevation_m=400.0),
        end_point=GPXPoint(lat=42.1, lon=9.1, elevation_m=900.0),
        start_time=datetime(2026, 8, 3, 6, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 8, 3, 14, 0, tzinfo=timezone.utc),
        duration_hours=8.0, distance_km=12.0, ascent_m=500.0, descent_m=0.0,
    )
    data = [
        _dp(h, ThunderLevel.MED if h == _MED_HOUR_UTC else ThunderLevel.NONE)
        for h in range(0, 24)
    ]
    ts = NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0),
        data=data,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=ts,
        aggregated=SegmentWeatherSummary(
            temp_min_c=10.0, temp_max_c=20.0, wind_max_kmh=10.0,
            gust_max_kmh=15.0, precip_sum_mm=0.0,
            thunder_level_max=ThunderLevel.MED,
        ),
        fetched_at=datetime.now(timezone.utc), provider="openmeteo",
    )


def _dc_with_thunder_threshold(threshold):
    """Vollstaendige UnifiedWeatherDisplayConfig (alle Metriken wie im
    Editor), geladen wie ein echter Trip: die Metrik-Eintraege gehen als
    gespeichertes JSON durch den Loader (``_parse_display_config``). Bei
    ``threshold`` traegt der Gewitter-Eintrag die alte, gespeicherte
    ``sms_threshold`` (seit #4023 kein Modellfeld mehr, wird beim Laden
    verworfen)."""
    from app.loader import _metric_to_dict, _parse_display_config

    basis = build_default_display_config()
    eintraege = [_metric_to_dict(mc) for mc in basis.metrics]
    if threshold is not None:
        for e in eintraege:
            if e["metric_id"] == "thunder":
                e["sms_threshold"] = threshold
        assert any("sms_threshold" in e for e in eintraege), "Messaufbau: kein Gewitter-Eintrag"
    geladen = _parse_display_config({"trip_id": basis.trip_id, "metrics": eintraege})
    return dataclasses.replace(basis, metrics=geladen.metrics)


def _render_html(dc) -> str:
    from output.renderers.email.html import render_html

    return render_html(
        segments=[_segment_reaching_med()],
        seg_tables=[[]],
        trip_name="Test-Trip",
        report_type="evening",
        dc=dc,
        night_rows=[],
        night_weather=None,
        changes=None,
        stage_name="Test-Etappe",
        stage_stats=None,
        multi_day_trend=None,
        compact_summary=None,
        tz=_TZ,
        friendly_keys=set(),
    )


def _render_plain(dc) -> str:
    from output.renderers.email.plain import render_plain

    return render_plain(
        segments=[_segment_reaching_med()],
        seg_tables=[[]],
        trip_name="Test-Trip",
        report_type="evening",
        dc=dc,
        night_rows=[],
        night_weather=None,
        changes=None,
        stage_name="Test-Etappe",
        stage_stats=None,
        multi_day_trend=None,
        compact_summary=None,
        tz=_TZ,
        friendly_keys=set(),
    )


def _render_compact(dc) -> str:
    from output.renderers.email.compact import render_compact

    return render_compact(
        segments=[_segment_reaching_med()],
        dc=dc,
        multi_day_trend=None,
        stability_result=None,
        tz=_TZ,
        report_type="evening",
        trip_name="Test-Trip",
        stage_name="Test-Etappe",
        stage_stats=None,
    )


# Issue #1474b Adversary F003: alle DREI echten Renderer-Einstiege -- ein
# kuenftiger vierter Renderer muesste hier ergaenzt werden, sonst faellt er
# durch dasselbe Loch wie html.py/compact.py in Runde 3.
_RENDER_FUNCS = {
    "html": _render_html,
    "plain": _render_plain,
    "compact": _render_compact,
}


@pytest.mark.parametrize("renderer_name", ["html", "plain", "compact"])
def test_configured_threshold_above_med_no_longer_suppresses_gewitter_ab_sentence(renderer_name):
    """Issue #2792 S1c-4b (E1, AC-19 e) -- umgekehrt: eine eigene
    Gewitter-Erwaehnungsschwelle 3.0 ('hoch') wirkt in KEINEM der drei
    Renderer-Einstiege mehr; bei einer Stundenreihe, die MED erreicht, zeigen
    render_html()/render_plain()/render_compact() den Uhrzeit-Satz -- das
    Praedikat ist die Ampel (Gewitter ab „leicht")."""
    dc = _dc_with_thunder_threshold(3.0)
    output = _RENDER_FUNCS[renderer_name](dc)
    # #1493: Muster statt Wortlaut.
    assert _UHRZEIT_SATZ_RE.search(output) is not None, (
        f"E1 ({renderer_name}): trotz eingestellter Schwelle 3.0 ('hoch') "
        "muss der Renderer bei einer Stundenreihe, die MED erreicht, den "
        f"Uhrzeit-Satz zeigen.\n{renderer_name}:\n{output}"
    )


@pytest.mark.parametrize("renderer_name", ["html", "plain", "compact"])
def test_unconfigured_threshold_still_shows_gewitter_ab_sentence(renderer_name):
    """Gegenprobe (derselbe Trip OHNE gespeicherte Schwelle): die Ampel
    (Gewitter ab „leicht") liegt unter MED -- der Satz MUSS in allen drei
    Renderern erscheinen. Dass die gespeicherte Schwelle kein Zeichen
    aendert, belegt ``test_4023_gespeicherte_schwelle_aendert_kein_zeichen``."""
    dc = _dc_with_thunder_threshold(None)
    output = _RENDER_FUNCS[renderer_name](dc)
    assert _UHRZEIT_SATZ_RE.search(output) is not None, (
        f"Gegenprobe ({renderer_name}): ohne eigene Schwellen-Einstellung "
        "(Standard 1.0, 'ab leicht') muss der Renderer den Satz "
        f"'Gewitter ab' bei einer Stundenreihe zeigen, die MED erreicht.\n"
        f"{renderer_name}:\n{output}"
    )


@pytest.mark.parametrize("renderer_name", ["html", "plain", "compact"])
def test_4023_gespeicherte_schwelle_aendert_kein_zeichen(renderer_name):
    """#4023 AC-5: derselbe Trip einmal mit gespeicherter Gewitter-
    ``sms_threshold`` 3.0, einmal ohne, beide ueber den Loader geladen --
    die Ausgabe jedes Renderer-Einstiegs ist zeichengleich."""
    mit = _RENDER_FUNCS[renderer_name](_dc_with_thunder_threshold(3.0))
    ohne = _RENDER_FUNCS[renderer_name](_dc_with_thunder_threshold(None))
    assert mit == ohne, f"{renderer_name}: gespeicherte Schwelle aendert die Ausgabe"
