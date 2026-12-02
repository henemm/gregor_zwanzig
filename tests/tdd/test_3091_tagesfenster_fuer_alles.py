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
    # Das Etappenaggregat (Gehzeit 08-12) folgt der geaenderten Zeitreihe, wie es
    # der Produktivpfad taete: Wolkenmittel (90+4*50)/5 = 58 %.
    seg.aggregated = dataclasses.replace(seg.aggregated, cloud_avg_pct=58)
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


def _rc(start: int, end: int) -> TripReportConfig:
    return TripReportConfig(trip_id="x", day_window_start_hour=start, day_window_end_hour=end)


def test_ac8_fenster_nach_etappenende_zeigt_keine_phantomstunden():
    """AC-8 (F001): Fenster 14-19 beginnt NACH der Ankunft (Etappe 08-12). Kein
    Mitternachtsueberlauf: die Segmenttabelle bleibt leer, die Werte kommen nur
    vom Ziel (13 Grad), nie aus Phantomstunden der Segment-Zeitreihe (15/20)."""
    r = _report(rc=_rc(14, 19))
    block = _segment_block(r.email_plain.splitlines())
    assert _hours(block) == [], block
    sms = F.sms_temp(r)
    assert (sms.low, sms.high) == (13.0, 13.0), sms.raw
    assert F.mail_temp(r).as_pair() == (13.0, 13.0), F.pill_lines(r)


def test_ac9_fenster_endet_vor_etappenende_kappt_zeilen_und_werte():
    """AC-9 (F002): Fenster 4-10, Etappe 08-12: Zeilen 04-10, Werte nur bis 10
    (der 20-Grad-Wert um 11 Uhr zaehlt nicht)."""
    r = _report(rc=_rc(4, 10))
    block = _segment_block(r.email_plain.splitlines())
    assert _hours(block) == [4, 5, 6, 7, 8, 9, 10], block
    sms = F.sms_temp(r)
    assert (sms.low, sms.high) == (3.0, 15.0), sms.raw


def test_ac10_fenster_vor_etappenstart_zeigt_nie_stunden_nach_ankunft():
    """AC-10 (F001): Fenster 4-7 liegt vor der Etappe 08-12: Zeilen 04-07, nie
    Stunden ab der Ankunft."""
    r = _report(rc=_rc(4, 7))
    block = _segment_block(r.email_plain.splitlines())
    assert _hours(block) == [4, 5, 6, 7], block


def test_ac11_kurzzusammenfassung_wolken_folgen_dem_fenster():
    """AC-11 (F004): 90 % Wolken um 08 Uhr liegen vor Fenster 10-19. Der
    Wolkenmittelwert des Kurzzusammenfassungs-Satzes (Klartext-Wert) folgt dem
    Fenster (50 %), nicht der Gehzeit (58 %)."""
    from output.renderers.trip_report import TripReportFormatter
    import dataclasses as dc_

    base = F.dc(*_METRICS)
    metrics = [dc_.replace(m, use_friendly_format=False) if m.metric_id == "cloud_total" else m
               for m in base.metrics]
    r = TripReportFormatter().format_email(
        _segments(), trip_name=F.TRIP_NAME, report_type="morning",
        night_weather=F.night_weather(12, temp_min=9.0, felt_min=6.0),
        display_config=dc_.replace(base, metrics=metrics), stage_name=F.STAGE_NAME,
        tz=F.TZ, report_config=_RC,
    )
    satz = F.compact_sentence(r)
    assert "Wolken 50%" in satz, satz
    assert "58" not in satz, satz


def test_ac6b_ausblick_fenster_ende_wirkt_in_der_zeile():
    """AC-6b (F003): Fenster 4-10, Etappe 08-12 mit 20 Grad um 11 Uhr. Die
    Ausblick-Zeile kennt nur Werte bis 10 (Tief 3, Hoch 15); die 20 Grad um 11
    duerfen nicht zaehlen. Faellt die Verdrahtung auf das Standardfenster 4-19
    zurueck, steht dort 20 -- unabhaengig von der Prozess-Zeitzone."""
    from app.trip import Stage, Trip, Waypoint
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    segs = _segments()
    trip = Trip(
        id="t3091b", name="T", report_config=_rc(4, 10),
        stages=[Stage(id="S1", name="E7", date=date(2026, 7, 20),
                      waypoints=[Waypoint(id="W1", name="O", lat=42.0, lon=9.0,
                                          elevation_m=500)])],
    )
    row = trend_zeile(trip, aggregate_stage(segs), segs, "Mo", F.TZ, report_type="morning")
    assert (row["temp_lo"], row["temp_hi"]) == (3, 15), row


# ---------------------------------------------------------------------------
# AC-12: Segmentregel segment_window_points (idx 0 / idx > 0 / Mitternacht)
# ---------------------------------------------------------------------------

def _stunden(punkte) -> list[int]:
    from utils.timezone import local_hour

    return sorted({local_hour(p.ts, F.TZ) for p in punkte})


def _mitternachtsetappe():
    """Etappe 22:00 -> 02:00 Folgetag (Ortszeit), Zeitreihe ueber zwei Tage."""
    seg = F.build_segments([(8, 12)], {}, {})[0]
    data = [F._dp(h, temp=15.0, felt=10.0, day=F.DAY + d) for d in (0, 1) for h in range(24)]
    seg.timeseries = NormalizedTimeseries(meta=seg.timeseries.meta, data=data)
    seg.segment = dataclasses.replace(
        seg.segment, start_time=F.local_to_utc(22),
        end_time=F.local_to_utc(2, day=F.DAY + 1),
    )
    return [seg]


def test_ac12_mitternachtsetappe_erster_teil_beginnt_am_fensterstart():
    """AC-12 (Runde 2, Pkt 3): Etappe 22-02, Fenster 20-03. Der ERSTE Teil
    beginnt am Fensterstart (20, 21 vor der Etappe sind erlaubt), nicht am
    Segmentstart 22. Mutation ``start_h = seg_start_h`` macht das rot."""
    from output.renderers.day_window import segment_window_points

    punkte = segment_window_points(_mitternachtsetappe(), 0, F.TZ, 20, 3)
    assert _stunden(punkte) == [0, 1, 2, 20, 21, 22, 23]


def test_ac12_folgeteil_beginnt_am_eigenen_start_nicht_am_fensterstart():
    """AC-12: Etappe aus zwei Teilen 08-10, 10-12, Standardfenster 4-19. Teil 1
    zeigt 04-10 (Fensterstart), Teil 2 nur 10-12 (eigener Start, nicht 04)."""
    from output.renderers.day_window import segment_window_points

    segs = F.build_segments([(8, 10), (10, 12)], {}, {})
    assert _stunden(segment_window_points(segs, 0, F.TZ, 4, 19)) == [4, 5, 6, 7, 8, 9, 10]
    assert _stunden(segment_window_points(segs, 1, F.TZ, 4, 19)) == [10, 11, 12]


def test_ac12_fenster_ueber_mitternacht_20_bis_10_bei_tagesetappe():
    """AC-12: Fenster 20-10 und Etappe 08-12: nur die Stunden 00-10 (vor der
    Ankunft und im Fenster), nie die Abendstunden 20-23 nach der Ankunft."""
    from output.renderers.day_window import segment_window_points

    segs = F.build_segments([(8, 12)], {}, {})
    assert _stunden(segment_window_points(segs, 0, F.TZ, 20, 10)) == list(range(0, 11))
