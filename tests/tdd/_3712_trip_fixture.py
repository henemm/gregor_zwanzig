"""Gemeinsame Fixture der #3712-Tests (Trip-Telegram, erste Nachricht mit Achtung-Block).

SPEC: docs/specs/modules/feat_3712_trip_telegram_achtung.md

Kein Test-Modul (fuehrender Unterstrich -> pytest sammelt nicht). Echte
Modellobjekte, echter Einstieg ``TripReportFormatter.format_email`` (einziger
Produktiv-Aufrufer des Trip-Telegram-Renderers), netzfrei, kein Mock.

Drei Lagen (Stundenprofil, Tag 29.10.2026, feste Zone +02:00):

* ``ruhig``: kein Wert ab gelb (Ampel "allgemein"), keine Warnung.
* ``gewitter``: Konzept Szenario 1 (Testdaten) -- Gewitter, Sturmboeen, Starkregen
  von 13 bis 16 Uhr. Segment 1 (07-11) bleibt ruhig, die auffaelligen Stunden
  liegen in Segment 2 (11-14) und im Ziel (14-16 bzw. bis Fensterende).
* ``frueh``: alles ruhig bis auf Boeen 40 km/h um 05 Uhr -- VOR dem Start, also
  in keiner Segment-Stundenzeile (Achtung-Zeile ohne Segmentzusatz, nichts
  erfinden).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from app.models import (
    ForecastDataPoint, ForecastMeta, GPXPoint, MetricConfig, NormalizedTimeseries,
    Provider, SegmentWeatherData, SegmentWeatherSummary, StabilityResult, ThunderLevel,
    TripSegment, UnifiedWeatherDisplayConfig,
)
from output.renderers.trip_report import TripReportFormatter
from services.official_alerts.models import OfficialAlert

TZ = ZoneInfo("Etc/GMT-2")  # feste Zone +02:00 (POSIX-Vorzeichen invertiert)
TAG = date(2026, 10, 29)
START = datetime(2026, 10, 29, 0, 0, tzinfo=TZ)
TRIP_NAME = "GR20 Nord"
STAGE_NAME = "E1"

#: (segment_id, (km von, km bis), (Startstunde, Endstunde)) -- Konzept Szenario 1.
SEGMENTE = [
    (1, (0.0, 6.2), (7, 11)),
    (2, (6.2, 11.0), (11, 14)),
    ("Ziel", (11.0, 14.2), (14, 16)),
]

#: Konzept Szenario 1: neun Groessen (zwei ueber der 7-Spalten-Grenze -> Kappungshinweis).
METRIKEN_GEWITTER = ["temperature", "wind", "gust", "precipitation", "rain_probability",
                     "thunder", "cloud_total", "visibility", "freezing_level"]
#: Ohne Kappung (sieben Groessen).
METRIKEN_SIEBEN = ["temperature", "wind", "gust", "precipitation", "rain_probability",
                   "thunder", "freezing_level"]

LAGEN = ("ruhig", "gewitter", "frueh")


def werte(lage: str, h: int) -> dict:
    """Stundenwerte (Ortszeit ``h``) je Lage -- die eine Wahrheit der Fixture."""
    w = dict(
        t2m_c=round(8.0 + 0.4 * h, 1), wind_chill_c=round(7.0 + 0.4 * h, 1),
        wind10m_kmh=10.0, gust_kmh=18.0, precip_1h_mm=0.0, pop_pct=10.0,
        cloud_total_pct=20, thunder_level=ThunderLevel.NONE, humidity_pct=60,
        visibility_m=30000, freezing_level_m=2800, uv_index=1.0, dni_wm2=400.0,
        dewpoint_c=4.0, pressure_msl_hpa=1015.0, wind_direction_deg=270,
    )
    if lage == "gewitter":
        stark = {
            13: dict(wind10m_kmh=40.0, gust_kmh=70.0, precip_1h_mm=4.0, pop_pct=95.0,
                     cloud_total_pct=95, thunder_level=ThunderLevel.MED, visibility_m=1500),
            14: dict(wind10m_kmh=45.0, gust_kmh=80.0, precip_1h_mm=14.0, pop_pct=95.0,
                     cloud_total_pct=95, thunder_level=ThunderLevel.HIGH),
            15: dict(wind10m_kmh=52.0, gust_kmh=88.0, precip_1h_mm=22.0, pop_pct=95.0,
                     cloud_total_pct=95, thunder_level=ThunderLevel.HIGH),
            16: dict(wind10m_kmh=56.0, gust_kmh=91.0, precip_1h_mm=6.0, pop_pct=95.0,
                     cloud_total_pct=95, thunder_level=ThunderLevel.MED),
        }
        w.update(stark.get(h, {}))
        w["freezing_level_m"] = 3200
    elif lage == "frueh":
        if h == 5:
            w["gust_kmh"] = 40.0
    elif lage != "ruhig":
        raise ValueError(lage)
    return w


def _meta(**fallback) -> ForecastMeta:
    return ForecastMeta(provider=Provider.OPENMETEO, model="fixture-3712",
                        run=START.astimezone(timezone.utc), grid_res_km=1.0,
                        interp="point_grid", **fallback)


def segment(lage: str, seg_id, km, stunden, *, alerts=(), unabrufbar: bool = False,
            fallback: Optional[dict] = None) -> SegmentWeatherData:
    data = [ForecastDataPoint(ts=START + timedelta(hours=h), **werte(lage, h)) for h in range(24)]
    seg = TripSegment(
        segment_id=seg_id,
        start_point=GPXPoint(lat=42.0, lon=9.0, elevation_m=1200.0,
                             distance_from_start_km=km[0]),
        end_point=GPXPoint(lat=42.1, lon=9.1, elevation_m=1800.0,
                           distance_from_start_km=km[1]),
        start_time=START + timedelta(hours=stunden[0]),
        end_time=START + timedelta(hours=stunden[1]),
        duration_hours=float(stunden[1] - stunden[0]), distance_km=km[1] - km[0],
        ascent_m=850.0, descent_m=250.0,
    )
    fenster = [d for d in data if stunden[0] <= d.ts.astimezone(TZ).hour <= stunden[1]]
    return SegmentWeatherData(
        segment=seg,
        timeseries=NormalizedTimeseries(meta=_meta(**(fallback or {})), data=data),
        aggregated=SegmentWeatherSummary(
            temp_min_c=min(d.t2m_c for d in fenster), temp_max_c=max(d.t2m_c for d in fenster),
            wind_max_kmh=max(d.wind10m_kmh for d in fenster),
            gust_max_kmh=max(d.gust_kmh for d in fenster),
            precip_sum_mm=sum(d.precip_1h_mm for d in fenster),
            pop_max_pct=max(d.pop_pct for d in fenster),
        ),
        fetched_at=START + timedelta(hours=5), provider="openmeteo",
        official_alerts=list(alerts), official_alerts_unavailable=unabrufbar,
    )


def warnung(nr: int = 0, *, label: str = "Gewitter", level: int = 3,
            hazard: str = "thunderstorm") -> OfficialAlert:
    """Amtliche Warnung (MeteoAlarm), Gueltigkeit 12-18 Uhr (+nr Stunden)."""
    return OfficialAlert(
        source="meteoalarm", hazard=hazard, level=level, label=label,
        valid_from=START.replace(hour=12 + nr), valid_to=START.replace(hour=18 + nr),
        region_label="Haute-Corse",
    )


def segmente(lage: str, *, alerts=(), unabrufbar: bool = False,
             fallback: Optional[dict] = None) -> list[SegmentWeatherData]:
    return [segment(lage, sid, km, st, alerts=alerts, unabrufbar=unabrufbar, fallback=fallback)
            for sid, km, st in SEGMENTE]


def display_config(metriken=METRIKEN_GEWITTER) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="fixture-3712",
        metrics=[MetricConfig(metric_id=m, enabled=True, bucket="primary", order=i)
                 for i, m in enumerate(metriken)],
        updated_at=START,
    )


def stabilitaet(label: str = "FRAGIL") -> StabilityResult:
    return StabilityResult(label=label, confidence_pct=40)


def report(lage: str = "gewitter", *, lang: str = "de", metriken=METRIKEN_GEWITTER,
           report_type: str = "morning", stability: bool = False, warnungen: int = 0,
           unabrufbar: bool = False, starkregen: Optional[str] = None,
           fallback: Optional[dict] = None, trip_name: str = TRIP_NAME,
           multi_day_trend=None, outlook_state=None, day_comparison=None):
    """Echter Trip-Report (alle Kanaele) ueber ``TripReportFormatter.format_email``."""
    alerts = [warnung(i, label=["Gewitter", "Wind", "Regen"][i % 3],
                      hazard=["thunderstorm", "wind", "rain"][i % 3]) for i in range(warnungen)]
    return TripReportFormatter().format_email(
        segmente(lage, alerts=alerts, unabrufbar=unabrufbar, fallback=fallback),
        trip_name=trip_name, report_type=report_type,
        display_config=display_config(metriken), tz=TZ, stage_name=STAGE_NAME,
        stability_result=stabilitaet() if stability else None,
        starkregen_hint_text=starkregen, multi_day_trend=multi_day_trend,
        outlook_state=outlook_state, day_comparison=day_comparison, lang=lang,
    )


def nachrichten(lage: str = "gewitter", **kw) -> list[str]:
    return list(report(lage, **kw).telegram_bubbles)


def nacht_mit_gewitter() -> NormalizedTimeseries:
    """Nacht-Zeitreihe ab 16 Uhr (ruhig) mit Gewitter "mittel" um 17/18 Uhr --
    NACH der Ankunft: das Tagesfenster (04-19) sieht es, keine Segment-
    Stundenzeile (Ziel endet 15 Uhr) traegt es (#1317/#1498)."""
    punkte = []
    for h in range(16, 31):
        w = werte("ruhig", h % 24)
        if h in (17, 18):
            w["thunder_level"] = ThunderLevel.MED
        punkte.append(ForecastDataPoint(ts=START + timedelta(hours=h), **w))
    return NormalizedTimeseries(meta=_meta(), data=punkte)


def report_nachtgewitter(*, lang: str = "de"):
    """Ruhiger Trip, Abend-Briefing, Gewitter erst nach der Ankunft."""
    return TripReportFormatter().format_email(
        segmente("ruhig"), trip_name=TRIP_NAME, report_type="evening",
        display_config=display_config(METRIKEN_SIEBEN), tz=TZ, stage_name=STAGE_NAME,
        night_weather=nacht_mit_gewitter(), lang=lang,
    )


# ---------------------------------------------------------------------------
# Referenz "vor dem Umbau" (AC-11/AC-12): einmalig mit dem Code VOR #3712 erzeugt
# ---------------------------------------------------------------------------

REFERENZ = (Path(__file__).resolve().parents[1] / "fixtures" / "feat_3712"
            / "referenz_vor_umbau.json")
#: Fester Zeitpunkt fuer alle Referenz-Renderings (Mail traegt einen Sendezeitpunkt).
JETZT = "2026-10-29T04:00:00+00:00"


def golden_bubbles(lang: str, *, error_segment: bool = False) -> list:
    """TelegramBubble-Objekte der bestehenden Golden-Fixture (direkter Renderer)."""
    from tests.helpers.telegram_briefing_fixture import build_bubbles

    return build_bubbles(lang=lang, error_segment=error_segment)


def kanaele(lang: str) -> dict:
    """Alle Nicht-Telegram-rich-Kanaele des Gewitter-Briefings (mit Warnung,
    Wetterlage, Vortag) -- unter festem Zeitpunkt."""
    from freezegun import freeze_time

    from tests.helpers.telegram_briefing_fixture import _day_comparison

    with freeze_time(JETZT):
        r = report("gewitter", lang=lang, warnungen=1, stability=True,
                   day_comparison=_day_comparison())
    return {
        "sms": r.sms_text, "premium_sms": r.premium_sms_text,
        "telegram_kurzform": r.telegram_kurzform_text,
        "email_plain": r.email_plain, "email_html": r.email_html,
        "telegram_rich": list(r.telegram_bubbles),
    }


def orte_telegram(lang: str) -> list[str]:
    from tests.tdd._telegram_orte_fixtures import ZEHN, preset, rendere

    return rendere(preset(ZEHN), lang=lang)[1]


def referenz_erzeugen() -> None:  # pragma: no cover - nur einmalig VOR dem Umbau
    """``uv run python -c "from tests.tdd._3712_trip_fixture import referenz_erzeugen as r; r()"``"""
    import json

    daten: dict = {"golden": {}, "kanaele": {}, "orte_telegram": {}}
    for lang in ("de", "en"):
        for fehler in (False, True):
            bubbles = golden_bubbles(lang, error_segment=fehler)
            daten["golden"][f"{lang}{'_fehlersegment' if fehler else ''}"] = [
                {"text": b.text, "reply_markup": b.reply_markup} for b in bubbles]
        daten["kanaele"][lang] = kanaele(lang)
        daten["orte_telegram"][lang] = orte_telegram(lang)
    REFERENZ.parent.mkdir(parents=True, exist_ok=True)
    REFERENZ.write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def referenz() -> dict:
    import json

    return json.loads(REFERENZ.read_text(encoding="utf-8"))
