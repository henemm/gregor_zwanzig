"""TDD RED -- Bug #3396: Grosswetterlage fehlt bei normalen Tagesetappen.

SPEC: docs/specs/modules/fix_3396_grosswetterlage_tagesetappe.md (AC-1 .. AC-8)
Kontext: docs/context/fix-3396-grosswetterlage-tagesetappe.md (## Analysis)

Ursache: ``WeatherPatternService.compute_for_trip`` sammelt ``confidence_pct``
nur aus Datenpunkten der HEUTIGEN Etappe mit UTC-Datum > Briefing-Datum. Bei
einer Tagesetappe gibt es solche Punkte nicht -> kein Label. Zweiter Fehler:
UTC-Tag gegen Ortstag (#3546).

Zielverhalten (Variante A der Spec), geprueft dort, wo es WIRKT -- am
Ergebnis von ``trip_anreicherung_bauen`` (der eine Baustein, den Versand UND
Vorschau benutzen) bzw. an der echten Zeile aus ``_build_stage_trend``:

* ``_build_stage_trend`` traegt je Zeile additiv
  ``row["confidence_pct_min"]`` (Minimum ueber die Segmente der Etappe).
* ``trip_anreicherung_bauen`` berechnet die Wetterlage NACH dem Trend aus
  ``trend_result.rows[*]["confidence_pct_min"]`` der bis zu 3 naechsten
  Folge-Etappen (Minimum, Schwellen 75/50 ueber ``compute_stability``).
* Ohne verwertbaren Trend (Ausblick aus, ``None``, UNAVAILABLE, ohne Werte)
  und ``render_options.show_stability`` an: Fallback ueber die NEUE
  Scheduler-Methode (vom Developer zu implementieren)::

      TripReportSchedulerService._folge_etappen_konfidenz(
          trip, target_date, *, now_utc, tz=None,
      ) -> list[Optional[int]]

  Sie bereitet die naechsten bis zu 3 Folge-Etappen im Vorhersagehorizont
  wie Trend-Phase 1 vor (``_convert_trip_to_segments``, Horizont-Pruefung
  ``is_within_forecast_horizon`` gegen ``trip_local_today``), holt sie ueber
  ``self._abrufe_fuer_etappen(vorbereitet)`` und liefert je Etappe
  ``aggregate_stage(seg_weather).confidence_pct_min`` (``None`` bei Fehler
  oder ohne Daten), in Etappenreihenfolge. Es werden keine Zeilen gerendert.
* ``show_stability`` aus => ``stability_result is None`` und KEIN Abruf.
* Kein UTC-Datumsfilter mehr: Punkte der heutigen Etappe nach UTC-Mitternacht
  ergeben kein Label (AC-7).
* Letzte Etappe => ``None``; alle Konfidenzen ``None`` => ``None``, kein Fehler.

Test-Politik: KEINE Mocks/patch. Echte Dataclasses (``Trip``/``Stage``,
``SegmentWeatherData``, ``TrendResult``, ``ReportRenderOptions``) und eine
Scheduler-UNTERKLASSE, die nur an den Netz-Naehten echte Daten liefert und
mitschreibt:

* ``_convert_trip_to_segments`` -> ein echtes ``TripSegment`` je Etappe
  (kein GPX-/Dateizugriff),
* ``_abrufe_fuer_etappen`` -> echte ``SegmentWeatherData`` mit vorgegebener
  Ensemble-Konfidenz je Etappendatum (statt Open-Meteo), zaehlt die Aufrufe
  und die abgerufenen Etappendaten,
* ``_fetch_night_weather`` / ``_build_thunder_forecast_from_trend_or_fetch``
  -> ``None`` (nicht Gegenstand; verhindert Netz und haelt den Abrufzaehler
  frei von Gewitter-Fallback-Abrufen).

``_build_stage_trend``, ``aggregate_stage``, ``trend_zeile``,
``compute_stability`` und ``trip_anreicherung_bauen`` laufen ECHT.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

import pytest

from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    MetricConfig,
    NormalizedTimeseries,
    OutlookState,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TrendResult,
    TripSegment,
    UnifiedWeatherDisplayConfig,
)
from app.trip import Stage, TimeWindow, Trip, Waypoint
from services import trip_briefing_aufbau as aufbau
from services.report_config_resolver import ReportRenderOptions
from services.trip_report_scheduler import TripReportSchedulerService

NEUE_METHODE = "_folge_etappen_konfidenz"

# Feste Uhr: heute = 15.07.2026 (Ortstag), Abendbriefing.
HEUTE = date(2026, 7, 15)
# Innsbruck (Europe/Vienna, UTC+2): 16:00 UTC = 18:00 Ortszeit, gleicher Tag.
ALPEN = (47.2692, 11.4041)
ALPEN_TZ = ZoneInfo("Europe/Vienna")
JETZT_ALPEN = datetime(2026, 7, 15, 16, 0, tzinfo=timezone.utc)
# Denver (America/Denver, UTC-6): 22:00 UTC = 16:00 Ortszeit am 15.07.;
# Punkte 01:00-04:00 UTC am 16.07. liegen am ORTSDATUM 15.07. (AC-7).
ROCKIES = (39.7392, -104.9903)
ROCKIES_TZ = ZoneInfo("America/Denver")
JETZT_ROCKIES = datetime(2026, 7, 15, 22, 0, tzinfo=timezone.utc)

_AGG_CONFIG = {
    "temp_min_c": "min",
    "temp_max_c": "max",
    "wind_max_kmh": "max",
    "gust_max_kmh": "max",
    "precip_sum_mm": "sum",
    "thunder_level_max": "max",
    "confidence_pct_min": "min",
}


# --------------------------------------------------------------------------- #
# Fixtures (echte Dataclasses)
# --------------------------------------------------------------------------- #
def _meta(tag: date) -> ForecastMeta:
    return ForecastMeta(
        provider=Provider.OPENMETEO, model="test",
        run=datetime(tag.year, tag.month, tag.day, 0, 0, tzinfo=timezone.utc),
        grid_res_km=1.0, interp="point_grid",
    )


def _dp(ts: datetime, konfidenz: Optional[int]) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=ts, t2m_c=15.0, wind10m_kmh=10.0, gust_kmh=20.0, precip_1h_mm=0.0,
        cloud_total_pct=50, thunder_level=ThunderLevel.NONE, humidity_pct=55,
        confidence_pct=konfidenz,
    )


def _segment(tag: date, coords, nr: int = 1) -> TripSegment:
    lat, lon = coords
    return TripSegment(
        segment_id=nr,
        start_point=GPXPoint(lat=lat, lon=lon, elevation_m=600.0),
        end_point=GPXPoint(lat=lat + 0.01, lon=lon + 0.01, elevation_m=800.0),
        start_time=datetime(tag.year, tag.month, tag.day, 7, 0, tzinfo=timezone.utc),
        end_time=datetime(tag.year, tag.month, tag.day, 15, 0, tzinfo=timezone.utc),
        duration_hours=8.0, distance_km=12.0, ascent_m=200.0, descent_m=0.0,
    )


def _segment_wetter(
    tag: date, coords, konfidenz: Optional[int], *, nr: int = 1,
    punkte: Optional[list[ForecastDataPoint]] = None,
) -> SegmentWeatherData:
    """Echtes ``SegmentWeatherData``; ``konfidenz`` landet wie nach
    ``_enrich_ensemble_for_trip`` in ``aggregated.confidence_pct_min`` und auf
    den Datenpunkten des Segmentfensters."""
    if punkte is None:
        punkte = [
            _dp(datetime(tag.year, tag.month, tag.day, h, 0, tzinfo=timezone.utc), konfidenz)
            for h in range(7, 16)
        ]
    return SegmentWeatherData(
        segment=_segment(tag, coords, nr),
        timeseries=NormalizedTimeseries(meta=_meta(tag), data=punkte),
        aggregated=SegmentWeatherSummary(
            temp_min_c=10.0, temp_max_c=20.0, wind_max_kmh=15.0, gust_max_kmh=25.0,
            precip_sum_mm=0.0, thunder_level_max=ThunderLevel.NONE,
            confidence_pct_min=konfidenz, aggregation_config=dict(_AGG_CONFIG),
        ),
        fetched_at=datetime(tag.year, tag.month, tag.day, 6, 0, tzinfo=timezone.utc),
        provider="openmeteo",
    )


def _trip(tage: list[date], coords=ALPEN, trip_id: str = "tdd-3396") -> Trip:
    lat, lon = coords
    stages = []
    for i, tag in enumerate(tage):
        wps = [
            Waypoint(id=f"S{i}A", name=f"Start {i + 1}", lat=lat, lon=lon, elevation_m=600,
                     time_window=TimeWindow(start=time(8, 0), end=time(8, 0))),
            Waypoint(id=f"S{i}B", name=f"Ziel {i + 1}", lat=lat + 0.01, lon=lon + 0.01,
                     elevation_m=800,
                     time_window=TimeWindow(start=time(16, 0), end=time(16, 0))),
        ]
        stages.append(Stage(id=f"S{i + 1}", name=f"Etappe {i + 1}", date=tag,
                            start_time=time(8, 0), waypoints=wps))
    dc = UnifiedWeatherDisplayConfig(
        trip_id=trip_id,
        metrics=[MetricConfig(metric_id="temperature", enabled=True, bucket="primary", order=0)],
        updated_at=JETZT_ALPEN,
        show_night_block=False,
    )
    return Trip(id=trip_id, name="TDD 3396 Wetterlage", stages=stages, display_config=dc)


def _optionen(trip: Trip, *, stabilitaet: bool, ausblick: bool) -> ReportRenderOptions:
    return ReportRenderOptions(
        email_format="full", show_stage_stats=True, show_stability=stabilitaet,
        show_compact_summary=True, show_multi_day_trend=ausblick,
        show_yesterday_comparison=False, display_config=trip.display_config,
    )


class _Scheduler(TripReportSchedulerService):
    """Echter Scheduler; nur die Netz-Naehte liefern vorgegebene echte Daten.

    ``konfidenz``: Etappendatum -> Ensemble-Konfidenz der Folge-Etappe.
    ``fehler``: Etappendaten, deren Abruf scheitert (Ensemble-/Netzfehler)."""

    def __init__(self, konfidenz: dict, coords=ALPEN, fehler=()) -> None:
        super().__init__(user_id="tdd-3396-nutzer")
        self.konfidenz = dict(konfidenz)
        self.coords = coords
        self.fehler = set(fehler)
        self.abrufe: list[list[date]] = []
        self.fallback_aufrufe: list[tuple] = []
        self.trend_aufrufe = 0

    def _convert_trip_to_segments(self, trip, target_date, **kw):
        self._last_converted_trip = None
        stage = trip.get_stage_for_date(target_date)
        if stage is None:
            return []
        return [_segment(target_date, self.coords)]

    def _abrufe_fuer_etappen(self, vorbereitet: list) -> list:
        self.abrufe.append([stage.date for stage, _segs, _trip in vorbereitet])
        ergebnis = []
        for item in vorbereitet:
            stage = item[0]
            if stage.date in self.fehler:
                ergebnis.append((item, None, RuntimeError("ensemble kaputt 3396")))
                continue
            k = self.konfidenz.get(stage.date)
            ergebnis.append((item, [
                _segment_wetter(stage.date, self.coords, k, nr=1),
                _segment_wetter(stage.date, self.coords, (k + 3) if k is not None else None, nr=2),
            ], None))
        return ergebnis

    def _build_stage_trend(self, *a, **kw):
        self.trend_aufrufe += 1
        return super()._build_stage_trend(*a, **kw)

    def _folge_etappen_konfidenz(self, *a, **kw):
        # Nur mitschreiben, dann die ECHTE (neue) Methode der Basisklasse.
        self.fallback_aufrufe.append((a, kw))
        return getattr(super(), NEUE_METHODE)(*a, **kw)

    def _fetch_night_weather(self, *a, **kw):
        return None

    def _build_thunder_forecast_from_trend_or_fetch(self, *a, **kw):
        return None

    @property
    def abgerufene_tage(self) -> list[date]:
        return [t for aufruf in self.abrufe for t in aufruf]


def _heute_wetter(coords=ALPEN) -> list[SegmentWeatherData]:
    """Heutige TAGESetappe: Segmentfenster 07-15 UTC, keine Konfidenz (die
    Ensemble-Anreicherung setzt sie nur im Segmentfenster, #288/#1983) und
    KEIN Punkt nach UTC-Mitternacht."""
    return [_segment_wetter(HEUTE, coords, None)]


def _anreichern(sched, trip, *, stabilitaet=True, ausblick=True,
                segment_weather=None, trend_result=aufbau._LADEN,
                jetzt=JETZT_ALPEN, tz=ALPEN_TZ, report_type="evening"):
    return aufbau.trip_anreicherung_bauen(
        sched, trip, HEUTE,
        segment_weather if segment_weather is not None else _heute_wetter(),
        report_type=report_type, now_utc=jetzt, trip_tz=tz,
        render_options=_optionen(trip, stabilitaet=stabilitaet, ausblick=ausblick),
        trend_result=trend_result,
    )


def _folgetage(n: int) -> list[date]:
    return [HEUTE + timedelta(days=i) for i in range(1, n + 1)]


def _label(anr):
    s = anr.stability_result
    return None if s is None else (s.label, s.confidence_pct)


# --------------------------------------------------------------------------- #
# AC-1: Tagesetappe + Ausblick an -> Wetterlage aus den Trend-Zeilen
# --------------------------------------------------------------------------- #
def test_ac1_trendzeile_traegt_confidence_pct_min_je_folge_etappe():
    """AC-1 (Datenquelle): GIVEN drei Folge-Etappen mit Ensemble-Konfidenz
    80/70/90 (zweites Segment je +3) / WHEN der ECHTE ``_build_stage_trend``
    laeuft / THEN traegt jede Zeile ``confidence_pct_min`` = Minimum ueber die
    Segmente der Etappe (80/70/90), in Etappenreihenfolge."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (80, 70, 90))))

    trend = sched._build_stage_trend(trip, HEUTE, now_utc=JETZT_ALPEN, tz=ALPEN_TZ)

    assert trend.state is OutlookState.FOUND and trend.rows, trend
    assert [r["date"] for r in trend.rows] == tage
    assert [r.get("confidence_pct_min", "FEHLT") for r in trend.rows] == [80, 70, 90], (
        "AC-1: Trend-Zeile traegt keinen Schluessel confidence_pct_min -- die "
        "Folge-Etappen-Konfidenz geht nach aggregate_stage verloren"
    )


def test_ac1_tagesetappe_mit_ausblick_zeigt_wetterlage():
    """AC-1: GIVEN heutige Tagesetappe ohne UTC-Mitternacht (keine Konfidenz
    im heutigen Wetter), drei Folge-Etappen 80/70/90, Schalter an, Ausblick an
    / WHEN der Versand-Baustein die Anreicherung baut / THEN Wetterlage
    WECHSELHAFT (Minimum 70) -- und ohne Fallback-Abruf (eine Abrufrunde,
    die des Trends)."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (80, 70, 90))))

    anr = _anreichern(sched, trip)

    assert anr.multi_day_trend and len(anr.multi_day_trend) == 3, "Vorbedingung: Trend gebaut"
    assert _label(anr) == ("WECHSELHAFT", 70), (
        f"AC-1: Tagesetappe ohne Wetterlage trotz Folge-Etappen-Konfidenz: {anr.stability_result!r}"
    )
    assert sched.abrufe == [tage], (
        f"AC-1: bei Ausblick an kein Zusatz-Abruf erlaubt, war {sched.abrufe}"
    )
    assert sched.fallback_aufrufe == []


def test_ac1_wetterlage_erscheint_in_der_gebauten_mail():
    """AC-1 (Wirkung beim Empfaenger): die Anreicherung der Tagesetappe
    erzeugt im echten Render-Weg den Wetterlage-Block mit Label."""
    import dataclasses

    from app.models import StabilityResult

    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (30, 70, 90))))
    anr = _anreichern(sched, trip)
    # Positivkontrolle: der Render-Weg zeigt ein gesetztes Label ueberhaupt.
    kontrolle = _rendern(trip, dataclasses.replace(
        anr, stability_result=StabilityResult(label="FRAGIL", confidence_pct=30)))
    assert "FRAGIL" in kontrolle.email_plain, "Fixture-Fehler: Label wird nie gerendert"
    report = _rendern(trip, anr)
    assert "FRAGIL" in report.email_plain, (
        f"AC-1: Mail der Tagesetappe ohne Wetterlage-Label:\n{report.email_plain}"
    )


def _rendern(trip, anr):
    return aufbau.trip_report_rendern(
        segment_weather=_heute_wetter(), trip=trip, report_type="evening",
        display_config=trip.display_config, profile=trip.aggregation.profile,
        report_config=trip.report_config,
        render_options=_optionen(trip, stabilitaet=True, ausblick=True), tz=ALPEN_TZ,
        stage_name=anr.stage_name, stage_stats=anr.stage_stats,
        stability_result=anr.stability_result, night_weather=anr.night_weather,
        thunder_forecast=anr.thunder_forecast, multi_day_trend=anr.multi_day_trend,
        outlook_state=anr.outlook_state, outlook_horizon_days=anr.outlook_horizon_days,
    )


# --------------------------------------------------------------------------- #
# AC-2: Ausblick aus -> Fallback-Abruf der Folge-Etappen
# --------------------------------------------------------------------------- #
def test_ac2_neue_methode_liefert_konfidenz_der_naechsten_drei_folge_etappen():
    """AC-2 (Nahtstelle): GIVEN vier Folge-Etappen 60/85/90/10 / WHEN
    ``_folge_etappen_konfidenz`` laeuft / THEN liefert sie die Etappen-Minima
    der naechsten DREI (60/85/90) und ruft genau diese ueber
    ``_abrufe_fuer_etappen`` ab."""
    tage = _folgetage(4)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (60, 85, 90, 10))))

    werte = getattr(TripReportSchedulerService, NEUE_METHODE)(
        sched, trip, HEUTE, now_utc=JETZT_ALPEN, tz=ALPEN_TZ,
    )

    assert list(werte) == [60, 85, 90]
    assert sched.abgerufene_tage == tage[:3]


def test_ac2_ausblick_aus_wetterlage_ueber_fallback():
    """AC-2: GIVEN Schalter an, Ausblick AUS, Folge-Etappen 60/85/90 / WHEN
    der Versand-Baustein baut / THEN Wetterlage WECHSELHAFT (60) ueber den
    Fallback, kein Trend gebaut, Abruf-Nahtstelle fuer genau die Folge-Etappen
    genutzt."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (60, 85, 90))))

    anr = _anreichern(sched, trip, ausblick=False)

    assert sched.trend_aufrufe == 0 and anr.multi_day_trend is None, "Vorbedingung: Ausblick aus"
    assert _label(anr) == ("WECHSELHAFT", 60), (
        f"AC-2: ohne Ausblick keine Wetterlage (kein Fallback): {anr.stability_result!r}"
    )
    assert len(sched.fallback_aufrufe) == 1, sched.fallback_aufrufe
    assert sched.abrufe == [tage]


@pytest.mark.parametrize("trend", [
    TrendResult(rows=None, state=OutlookState.UNAVAILABLE),
    "zeilen_ohne_werte",
], ids=["trend_unavailable", "trend_ohne_konfidenz"])
def test_ac2_unverwertbarer_trend_faellt_auf_fallback_zurueck(trend):
    """AC-2: GIVEN der Trend wurde (wie in der Vorschau) fertig uebergeben,
    ist aber nicht verwertbar (UNAVAILABLE bzw. Zeilen ohne Konfidenz) /
    WHEN gebaut wird / THEN holt der Fallback die Konfidenz (Minimum 55)."""
    tage = _folgetage(2)
    trip = _trip([HEUTE, *tage])
    if trend == "zeilen_ohne_werte":
        trend = _Scheduler({t: None for t in tage})._build_stage_trend(
            trip, HEUTE, now_utc=JETZT_ALPEN, tz=ALPEN_TZ)
        assert trend.rows, "Vorbedingung: Zeilen vorhanden"
    sched = _Scheduler(dict(zip(tage, (55, 80))))

    anr = _anreichern(sched, trip, trend_result=trend)

    assert _label(anr) == ("WECHSELHAFT", 55), anr.stability_result
    assert len(sched.fallback_aufrufe) == 1


# --------------------------------------------------------------------------- #
# AC-3: Vorschau == Versand
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ausblick", [True, False], ids=["ausblick_an", "ausblick_aus"])
def test_ac3_vorschau_und_versand_zeigen_dieselbe_wetterlage(ausblick):
    """AC-3: GIVEN derselbe Trip mit gleichem Wetterstand / WHEN der Versand
    den Trend im Baustein laedt und die Vorschau ihn vorab (nebenlaeufig,
    #1839) beschafft und uebergibt (bei Ausblick aus: ``None``) / THEN
    liefern beide dasselbe, gesetzte Label."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    konf = dict(zip(tage, (88, 76, 92)))

    versand = _anreichern(_Scheduler(konf), trip, ausblick=ausblick)

    vorschau_sched = _Scheduler(konf)
    vorab = (vorschau_sched._build_stage_trend(trip, HEUTE, now_utc=JETZT_ALPEN, tz=ALPEN_TZ,
                                               report_type="evening")
             if ausblick else None)
    vorschau = _anreichern(vorschau_sched, trip, ausblick=ausblick, trend_result=vorab)

    assert _label(versand) == ("STABIL", 76), versand.stability_result
    assert _label(vorschau) == _label(versand)


# --------------------------------------------------------------------------- #
# AC-4: letzte Etappe -> kein Block
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ausblick", [True, False], ids=["ausblick_an", "ausblick_aus"])
def test_ac4_letzte_etappe_ohne_wetterlage(ausblick):
    """AC-4: GIVEN die heutige Etappe ist die letzte / WHEN gebaut wird /
    THEN keine Wetterlage und kein Abruf."""
    trip = _trip([HEUTE - timedelta(days=1), HEUTE])
    sched = _Scheduler({})

    anr = _anreichern(sched, trip, ausblick=ausblick)

    assert anr.stability_result is None
    assert sched.abgerufene_tage == []


# --------------------------------------------------------------------------- #
# AC-5: Schalter aus -> kein Block, kein Abruf
# --------------------------------------------------------------------------- #
def test_ac5_schalter_aus_ausblick_aus_kein_block_kein_abruf():
    """AC-5: GIVEN Schalter Grosswetterlage AUS, Ausblick aus / WHEN gebaut
    wird / THEN keine Wetterlage und die Abruf-Nahtstelle bleibt ungenutzt."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (40, 40, 40))))

    anr = _anreichern(sched, trip, stabilitaet=False, ausblick=False)

    assert anr.stability_result is None
    assert sched.fallback_aufrufe == [] and sched.abrufe == []


def test_ac5_schalter_aus_ausblick_an_kein_block():
    """AC-5: GIVEN Schalter AUS, Ausblick an mit Konfidenz-Zeilen / WHEN
    gebaut wird / THEN keine Wetterlage, nur der Trend-Abruf, kein Fallback."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (40, 40, 40))))

    anr = _anreichern(sched, trip, stabilitaet=False, ausblick=True)

    assert anr.stability_result is None
    assert sched.fallback_aufrufe == []
    assert sched.abrufe == [tage]


# --------------------------------------------------------------------------- #
# AC-6: alle Konfidenzen fehlen -> kein Block, Mail trotzdem
# --------------------------------------------------------------------------- #
def test_ac6_alle_konfidenzen_none_kein_block_mail_wird_gebaut():
    """AC-6: GIVEN Folge-Etappen ohne Konfidenz (Ensemble-Fehler), Ausblick
    an / WHEN Anreicherung und Mail gebaut werden / THEN keine Wetterlage,
    kein Fehler, Mail mit Ausblick entsteht."""
    tage = _folgetage(3)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler({t: None for t in tage})

    anr = _anreichern(sched, trip)
    report = _rendern(trip, anr)

    assert anr.stability_result is None
    assert anr.multi_day_trend and len(anr.multi_day_trend) == 3
    assert report.email_plain and report.email_html


def test_ac6_fallback_mit_abruffehler_kein_block_kein_fehler():
    """AC-6: GIVEN Ausblick aus und der Fallback-Abruf scheitert fuer jede
    Folge-Etappe / WHEN gebaut wird / THEN keine Wetterlage, keine Ausnahme,
    der Fallback wurde aber versucht."""
    tage = _folgetage(2)
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, (80, 80))), fehler=tage)

    anr = _anreichern(sched, trip, ausblick=False)

    assert anr.stability_result is None
    assert len(sched.fallback_aufrufe) == 1, "AC-6: Fallback gar nicht versucht"


# --------------------------------------------------------------------------- #
# AC-7: Punkte der heutigen Etappe nach UTC-Mitternacht sind kein Folgetag
# --------------------------------------------------------------------------- #
def _heute_rockies_nach_utc_mitternacht(konfidenz: int) -> list[SegmentWeatherData]:
    """Heutige Etappe in Denver, Abendstunden 19-22 Uhr Ortszeit = 01-04 UTC
    am 16.07. -- UTC-Datum morgen, ORTSdatum heute."""
    punkte = [_dp(datetime(2026, 7, 16, h, 0, tzinfo=timezone.utc), konfidenz)
              for h in range(1, 5)]
    for p in punkte:
        # ForecastDataPoint speichert ts naiv (= UTC); Vorbedingung Ortsdatum.
        ts = p.ts if p.ts.tzinfo else p.ts.replace(tzinfo=timezone.utc)
        assert ts.date() > HEUTE and ts.astimezone(ROCKIES_TZ).date() == HEUTE
    return [_segment_wetter(HEUTE, ROCKIES, konfidenz, punkte=punkte)]


def test_ac7_heutige_punkte_nach_utc_mitternacht_ergeben_kein_label():
    """AC-7: GIVEN nur die heutige Etappe traegt Konfidenz (30), mit Punkten
    nach UTC-Mitternacht am Ortsdatum heute; die Folge-Etappe hat keine Werte
    / WHEN gebaut wird / THEN kein Label (die Punkte zaehlen nicht als
    Folgetag)."""
    morgen = HEUTE + timedelta(days=1)
    trip = _trip([HEUTE, morgen], coords=ROCKIES)
    sched = _Scheduler({morgen: None}, coords=ROCKIES)

    anr = _anreichern(sched, trip, segment_weather=_heute_rockies_nach_utc_mitternacht(30),
                      jetzt=JETZT_ROCKIES, tz=ROCKIES_TZ)

    assert anr.stability_result is None, (
        f"AC-7: Punkte der heutigen Etappe nach UTC-Mitternacht als Folgetag gezaehlt: "
        f"{anr.stability_result!r}"
    )


def test_ac7_label_kommt_von_der_folge_etappe_nicht_von_heute():
    """AC-7: GIVEN heutige Punkte nach UTC-Mitternacht mit Konfidenz 30, die
    Folge-Etappe (Ortsdatum morgen) mit 90 / WHEN gebaut wird / THEN STABIL
    90 -- zugeordnet ueber das Ortsdatum der Folge-Etappe."""
    morgen = HEUTE + timedelta(days=1)
    trip = _trip([HEUTE, morgen], coords=ROCKIES)
    sched = _Scheduler({morgen: 90}, coords=ROCKIES)

    anr = _anreichern(sched, trip, segment_weather=_heute_rockies_nach_utc_mitternacht(30),
                      jetzt=JETZT_ROCKIES, tz=ROCKIES_TZ)

    assert _label(anr) == ("STABIL", 90), anr.stability_result


# --------------------------------------------------------------------------- #
# AC-8: Minimum der bis zu 3 naechsten Folge-Etappen, Schwellen 75/50
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("werte, erwartet", [
    ((90, 60, 40, 10), ("FRAGIL", 40)),        # vierte Etappe ignoriert
    ((90, 80, 78), ("STABIL", 78)),
    ((90, 80, 74), ("WECHSELHAFT", 74)),
    ((75, 90, 95), ("STABIL", 75)),
    ((50, 90, 95), ("WECHSELHAFT", 50)),
    ((49, 90, 95), ("FRAGIL", 49)),
    ((None, 60, 90), ("WECHSELHAFT", 60)),     # fehlender Wert wird uebergangen
])
@pytest.mark.parametrize("ausblick", [True, False], ids=["trend", "fallback"])
def test_ac8_minimum_der_naechsten_drei_folge_etappen(werte, erwartet, ausblick):
    """AC-8: GIVEN Folge-Etappen mit den Konfidenzen ``werte`` / WHEN gebaut
    wird (Quelle Trend bzw. Fallback) / THEN Label = compute_stability(min der
    naechsten bis zu 3), Grenzen 75/74 und 50/49; eine vierte Etappe zaehlt
    nicht und wird im Fallback auch nicht abgerufen."""
    tage = _folgetage(len(werte))
    trip = _trip([HEUTE, *tage])
    sched = _Scheduler(dict(zip(tage, werte)))

    anr = _anreichern(sched, trip, ausblick=ausblick)

    assert _label(anr) == erwartet, f"{werte}: {anr.stability_result!r}"
    assert sched.abgerufene_tage == tage[:3]


# --------------------------------------------------------------------------- #
# AC-8 / Test 9: Folge-Etappe jenseits des Vorhersagehorizonts zaehlt nicht
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ausblick", [True, False], ids=["trend", "fallback"])
def test_ac8_folge_etappe_jenseits_horizont_fliesst_nicht_ein(ausblick):
    """Test 9: GIVEN Folge-Etappe morgen (90) und eine jenseits des
    Open-Meteo-Horizonts (heute+16, Konfidenz 20) / WHEN gebaut wird / THEN
    STABIL 90, die ferne Etappe wird weder abgerufen noch gezaehlt."""
    from providers.openmeteo import OPENMETEO_MAX_FORECAST_DAYS

    morgen = HEUTE + timedelta(days=1)
    fern = HEUTE + timedelta(days=OPENMETEO_MAX_FORECAST_DAYS + 1)
    trip = _trip([HEUTE, morgen, fern])
    sched = _Scheduler({morgen: 90, fern: 20})

    anr = _anreichern(sched, trip, ausblick=ausblick)

    assert _label(anr) == ("STABIL", 90), anr.stability_result
    assert fern not in sched.abgerufene_tage
