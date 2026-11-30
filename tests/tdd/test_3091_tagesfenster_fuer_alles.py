"""#3091: Das Tagesfenster gilt fuer ALLES (Ueberblickswerte und Stundentabellen).

SPEC: docs/specs/modules/feat_3091_tagesfenster_fuer_alles.md (AC-1 bis AC-7)
PO-Entscheidung 2026-11-30 (Issue #3091), ADR-0035, Kanal-Paritaet ADR-0095.

Aufbau: Etappe 08-12 (Ortszeit), Tagesfenster 10-19. Vor dem Fenster (08 Uhr)
liegt der Kaelte-/Wolken-Ausreisser; die Gehzeit (08-12) sieht ihn, das
Tagesfenster nicht. Nach der Ankunft liefert ``night_weather`` das Ziel
(mild: 13 Grad, gefuehlt 10). Alle Kanaele kommen aus EINEM echten
``format_email()``-Lauf; gelesen wird nur gerenderter Text. Keine Mocks.
"""
from __future__ import annotations

import dataclasses
import re
from datetime import date

from app.models import NormalizedTimeseries, TripReportConfig
from tests.tdd import _hiking_window_fixtures as F

_METRICS = (
    "temperature", "temperature_day_low", "temperature_day_high",
    "temperature_night", "wind_chill_day_low", "wind_chill_day_high",
    "wind_chill_night", "cloud_total", "humidity",
)
_RC = TripReportConfig(trip_id="x", day_window_start_hour=10, day_window_end_hour=19)


def _segments():
    """08 Uhr: 3 Grad (gefuehlt -2), 90 % Wolken, 99 % Feuchte -- vor dem Fenster."""
    segs = F.build_segments([(8, 12)], {8: 3.0, 11: 20.0}, {8: -2.0, 11: 12.0})
    seg = segs[0]
    data = [
        dataclasses.replace(dp, cloud_total_pct=90, humidity_pct=99)
        if dp.ts.replace(tzinfo=None) == F.local_to_utc(8).replace(tzinfo=None) else dp
        for dp in seg.timeseries.data
    ]
    seg.timeseries = NormalizedTimeseries(meta=seg.timeseries.meta, data=data)
    return segs


def _report(report_type="morning", rc=_RC):
    from output.renderers.trip_report import TripReportFormatter

    return TripReportFormatter().format_email(
        _segments(), trip_name=F.TRIP_NAME, report_type=report_type,
        night_weather=F.night_weather(12, temp_min=9.0, felt_min=6.0),
        display_config=F.dc(*_METRICS), stage_name=F.STAGE_NAME, tz=F.TZ,
        report_config=rc,
    )


def test_ac1_sms_und_premium_sms_folgen_dem_tagesfenster():
    r = _report()
    sms = F.sms_temp(r)
    # Fenster 10-19: Segment 10-12 (15/20) + Ziel 13-19 (13) -> L13 D20.
    assert (sms.low, sms.high) == (13.0, 20.0), sms.raw
    felt = F.sms_felt(r)
    assert (felt.low, felt.high) == (10.0, 12.0), felt.raw
    premium = r.premium_sms_text or ""
    assert premium, "Premium-SMS fehlt"
    assert re.search(r"\bD13/20\b", premium), premium
    assert not re.search(r"\bD3/", premium), premium


def test_ac2_mail_pillen_und_kurzzusammenfassung_im_fenster():
    r = _report()
    pills = F.pill_lines(r)
    assert F.mail_temp(r).as_pair() == (13.0, 20.0), pills
    assert not any("08:00" in p for p in pills), pills
    assert F.compact_temp(r).as_pair() == (13.0, 20.0), F.compact_sentence(r)


def test_ac3_telegram_uebersicht_gleich_sms_und_mail():
    r = _report()
    tg = F.telegram_temp(r)
    assert tg.as_pair() == (13.0, 20.0), tg.raw
    assert tg.as_pair() == F.sms_temp(r).as_pair() == F.mail_temp(r).as_pair()


def _hours(lines):
    return [int(m.group(1)) for ln in lines if (m := re.match(r"\s*(\d{2})\s", ln))]


def _segment_block(plain: list[str]) -> list[str]:
    start = next(i for i, ln in enumerate(plain) if ln.startswith("━━ Segment"))
    end = next(i for i in range(start + 1, len(plain)) if plain[i].startswith("━━"))
    return plain[start:end]


def test_ac4_etappentabellen_nur_stunden_im_fenster():
    r = _report()
    block = _segment_block(r.email_plain.splitlines())
    assert _hours(block) == [10, 11, 12], block
    seg_bubble = next(
        (b if isinstance(b, str) else b.text) for b in r.telegram_bubbles
        if "<pre>" in (b if isinstance(b, str) else b.text)
    )
    assert _hours(seg_bubble.splitlines()) == [10, 11, 12], seg_bubble


def test_ac5_nachtfenster_bleibt_nachtfenster():
    r = _report("evening")
    night = F.sms_night(r)
    assert (night.low, night.high) == (9.0, 6.0), night.raw
    assert "Nacht am Ziel" in r.email_plain


def test_ac6_ausblick_folgt_dem_tagesfenster():
    from app.trip import Stage, Trip, Waypoint
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    segs = _segments()
    trip = Trip(
        id="t3091", name="T", report_config=_RC,
        stages=[Stage(id="S1", name="E7", date=date(2026, 7, 20),
                      waypoints=[Waypoint(id="W1", name="O", lat=42.0, lon=9.0,
                                          elevation_m=500)])],
    )
    row = trend_zeile(trip, aggregate_stage(segs), segs,
                      "Mo", F.TZ, report_type="morning")
    # Ohne Nachtdaten reicht das Fenster nur bis zur Ankunft: 10-12 -> Tief 15.
    assert row["temp_lo"] == 15 and row["temp_hi"] == 20, row


def test_ac7_standardfenster_ohne_eigene_angabe():
    r = _report(rc=None)
    block = _segment_block(r.email_plain.splitlines())
    assert _hours(block) == [4, 5, 6, 7, 8, 9, 10, 11, 12], block
    # Standard 4-19: der 08-Uhr-Wert (3 Grad) liegt im Fenster.
    assert F.sms_temp(r).low == 3.0
