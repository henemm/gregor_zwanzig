"""
Comparison Engine — extracted from the former NiceGUI compare page (Epic #129 Phase A.1; the source module was removed in Phase A.3).

Single processor for ski resort / location comparisons. Generates a
ComparisonResult that is consumed by both the Web UI and the email renderers,
guaranteeing identical content across all output formats.

No NiceGUI dependency.

SPEC: docs/specs/epic_129a_1_compare_helpers.md
"""
from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from app.cloud_cover import HOCHLAGE_SCHWELLE_M
from app.user import ComparisonResult, LocationResult, SavedLocation
from i18n import resolve_user_lang, t
from services.comparison_scoring import calculate_score
from services.weather_metrics import WeatherMetricsService, summarize_points
from utils.timezone import local_dt, location_tz, to_utc
from validation.ground_truth import BergfexScraper

if TYPE_CHECKING:
    from datetime import date
    from zoneinfo import ZoneInfo
    from app.models import ForecastDataPoint
    from app.profile import ActivityProfile
    from app.config import Settings

logger = logging.getLogger("comparison_engine")

# Issue #1305 (Scheibe A4 von Epic #1301): Vorhersagehorizont fuer den
# Ortsvergleich. Seit A2 (#1303) liefert OpenMeteo bis zu
# OPENMETEO_MAX_FORECAST_DAYS=15 Tage; 96h (4 Tage) deckt den spaeteren
# 3-Tage-Ausblick (Scheibe B4) ab und bleibt weit unter der API-Grenze.
# EINE Konstante fuer Versand + Vorschau + beide Engine-Defaults verhindert
# Drift zwischen den Pfaden (Fehlerklasse #1297).
COMPARE_FORECAST_HOURS = 96

# ADR-0117: Fehlermarke des Segment-Wegs bei abgelehnter Buchung und der
# stabile Code, mit dem Vergleich und API die Ursache je Ort ausweisen.
KONTINGENT_GEDROSSELT = "budget_throttled"
KONTINGENT_CODE = "abruf_kontingent_erschoepft"


def compare_fetch_window(
    now: datetime, hours: int = COMPARE_FORECAST_HOURS, tz: Optional["ZoneInfo"] = None,
) -> tuple[datetime, datetime]:
    """Abruf-Fenster des Ortsvergleichs (Issue #2234), beide Werte in UTC.

    Start = ``now`` auf die volle Stunde abgerundet, Ende = 23:59:59 UTC des
    Kalendertags von ``now + hours``. Der Provider fragt tageweise ab, das
    Fenster liefert also dieselben Daten wie ``now .. now+hours`` (kein
    Extra-Tag), ist aber innerhalb einer Stunde identisch und deckt spaetere
    Aufrufe desselben Zieltags -- erst damit greift die Covers-Regel des
    geteilten Caches und der Single-Flight im Vergleich.

    Issue #3900: mit Ortszone ``tz`` reicht das Fenster mindestens bis zum Ende
    des letzten ORTStags -- in UTC-8 endete der dritte Ausblickstag sonst um
    15 Uhr. Massgeblich ist das Stundenende, sonst spraenge das Ende in
    Halbstunden-Zonen mitten in der Stunde."""
    now_utc = to_utc(now)
    start = now_utc.replace(minute=0, second=0, microsecond=0)
    target_day = (now_utc + timedelta(hours=hours)).date()
    end = datetime.combine(target_day, time(23, 59, 59), tzinfo=timezone.utc)
    if tz is not None:
        ortstag = local_dt(start + timedelta(hours=hours, minutes=59), tz).date()
        end = max(end, to_utc(datetime.combine(ortstag, time(23, 59, 59), tzinfo=tz)))
    return start, end


def _fetch_compare_series(
    loc: SavedLocation, hours: int, user_id: Optional[str],
) -> tuple:
    """Rohe Zeitreihe eines Orts ueber den geteilten Segment-Weg (Issue #2234):
    Cache-get -> Single-Flight -> Budget-Gate -> Fetch -> put, wie Trip- und
    Compare-Alarm-Pfad (Muster ``compare_location_weather_source.py``).

    Liefert ``(timeseries, None, None)`` oder ``(None, fehlertext, code)``;
    ``code`` ist ``abruf_kontingent_erschoepft``, wenn das interaktive
    Kontingent den Abruf abgelehnt hat (ADR-0117), sonst ``None``. Die
    ``segment_id`` ist nutzerneutral (Koordinate statt Orts-Kennung)."""
    from app.models import GPXPoint, TripSegment
    from providers.base import get_provider
    from services.segment_weather import SegmentWeatherService

    start, end = compare_fetch_window(
        datetime.now(timezone.utc), hours, tz=location_tz(loc))
    point = GPXPoint(lat=loc.lat, lon=loc.lon, elevation_m=loc.elevation_m,
                     distance_from_start_km=0.0)
    segment = TripSegment(
        segment_id=f"vergleich-{loc.lat:.4f}-{loc.lon:.4f}",
        start_point=point, end_point=point,
        start_time=start, end_time=end,
        duration_hours=(end - start).total_seconds() / 3600,
        distance_km=0.0, ascent_m=0, descent_m=0,
    )
    provider = get_provider("openmeteo")
    try:
        weather = SegmentWeatherService(provider).fetch_segment_weather(
            segment,
            enrich_ensemble=True,
            enrich_snow=True,
            # Versand nie gedrosselt; im interaktiven Kontext (Sofortvergleich,
            # ADR-0117) bucht der Segment-Weg stattdessen user_interactive.
            priority="user_briefing",
            user_id=user_id,  # Budget-Buchung beim ausloesenden Nutzer
        )
    finally:
        if hasattr(provider, "close"):
            provider.close()
    if weather.has_error and weather.error_message == KONTINGENT_GEDROSSELT:
        lang = resolve_user_lang(user_id or "")
        return None, t("vergleich.ort.abruf_kontingent_erschoepft", lang), KONTINGENT_CODE
    if weather.has_error:
        return None, _abruf_fehlertext(weather.error_message, user_id), None
    return weather.timeseries, None, None


def _abruf_fehlertext(meldung: Optional[str], user_id: Optional[str]) -> str:
    """Ersatztext in der Kontosprache (#2751).

    Issue #2961: die Meldung der Quelle (Ausnahmetext, kann Hosts/URLs tragen)
    landet nur im Log -- der Text geht in Mail, Telegram und API-Antwort."""
    if meldung:
        logger.warning("Ortsabruf fehlgeschlagen: %s", meldung)  # i18n-log
    return t("vergleich.ort.abruf_fehlgeschlagen", resolve_user_lang(user_id or ""))


def fetch_location_official_alerts(lat: float, lon: float) -> tuple:
    """Amtliche Warnungen eines Orts: ``(alerts, unavailable, query)``.

    Issue #1441 S2 (Adversary F002): ``query`` ist das Pro-Quelle-Ergebnis
    (``OfficialSourceQuery``) DESSELBEN Abrufs -- mitgeschnitten im Thread des
    Abrufs (kein Kontext-Rueckkanal ueber den Thread-Pool noetig), damit der
    Briefing-Senkpfad die GEZEIGTE Lage bewertet statt nachzufragen."""
    from services.official_alerts import collect_source_queries, get_official_alerts_with_status

    sink: list = []
    with collect_source_queries(sink):
        alerts, unavailable = get_official_alerts_with_status(lat, lon)
    return alerts, unavailable, (sink[-1] if sink else None)


def _filter_by_target_date_and_window(
    raw_data: List["ForecastDataPoint"], target_date: "date",
    start_hour: int, end_hour: int, tz: "ZoneInfo",
) -> List["ForecastDataPoint"]:
    """Filtert `raw_data` auf `target_date` + Zeitfenster — inkl. Mitternachts-
    Uebergang (Bug #399-Muster, analog `email/helpers.py::extract_hourly_rows()`,
    hier zusaetzlich mit Kalendertag-Bezug, weil `raw_data` mehrere Tage
    umfasst). `start_hour <= end_hour`: normales Fenster am `target_date`.
    `start_hour > end_hour`: das Fenster reicht von `target_date` abends bis
    `target_date + 1 Tag` morgens (Issue #1361/#1372 S1b, AC-3).

    Issue #1378: Kalendertag UND Stunde kommen aus der ORTSZEIT des Ortes
    (`tz`), nicht aus der rohen Serverzeit von `dp.ts` (naive UTC, Hausnorm
    #1345) — das eingestellte Fenster "9 bis 16 Uhr" ist Ortszeit. Die
    Fenster-Arithmetik selbst bleibt unveraendert, nur die Stunden-Quelle
    wechselt. Issue #1402: `tz` ist PFLICHTPARAMETER — der einzige Aufrufer
    (`ComparisonEngine.run()`) loest ihn immer schon ueber `location_tz()`
    auf (nie `None`); ein stiller UTC-Rueckfall hier wuerde einen fehlenden
    Aufloese-Schritt beim naechsten Aufrufer verstecken statt ihn auffallen
    zu lassen.

    Der Trip-Zwilling `day_window.build_day_window_points()` ist hier NICHT
    wiederverwendbar: er nimmt Segment-Zeitreihen + Nacht-Zeitreihe mit
    Ankunfts-/Schlafplatz-Logik entgegen und liefert stunden-deduplizierte
    Punkte, waehrend hier eine flache Mehrtages-Punktliste mit Kalendertag-
    Bezug gefiltert wird. Geteilt wird deshalb die Ebene darunter, die beide
    nutzen: der Aufloeser/Umrechner in `utils.timezone`.
    """
    from datetime import timedelta

    from utils.timezone import local_dt

    stamped = [(dp, local_dt(dp.ts, tz)) for dp in raw_data]
    if start_hour <= end_hour:
        return [
            dp for dp, local in stamped
            if local.date() == target_date and start_hour <= local.hour <= end_hour
        ]
    next_date = target_date + timedelta(days=1)
    return [
        dp for dp, local in stamped
        if (local.date() == target_date and local.hour >= start_hour)
        or (local.date() == next_date and local.hour <= end_hour)
    ]


def _vollstaendige_ausblickstage(
    raw_data: List["ForecastDataPoint"], tage: List["date"],
    time_window: tuple[int, int], tz: "ZoneInfo", ortsname: str,
) -> List["date"]:
    """Issue #3901: Ausblickstage, deren letzte Fensterstunde die Vorhersage noch
    erreicht (letzter Temperaturwert der Reihe; bei einem Fenster ueber
    Mitternacht am Folgemorgen). Ein angebrochener Tag entfaellt ganz, sonst
    stuenden Summen und Hoechstwerte eines Resttags in der Zeile."""
    start_hour, end_hour = time_window
    versatz = timedelta(days=1 if start_hour > end_hour else 0)
    letzter = max((local_dt(dp.ts, tz) for dp in raw_data if dp.t2m_c is not None),
                  default=None)
    voll = [d for d in tage if letzter is not None
            and (letzter.date(), letzter.hour) >= (d + versatz, end_hour)]
    for tag in tage:
        if tag not in voll:
            logger.warning(
                "Ort %s: Ausblickstag %s entfaellt — Vorhersage endet %s vor dem "  # i18n-log
                "Ende des Tagesfensters", ortsname, tag, letzter,
            )
    return voll


class ComparisonEngine:
    """
    Single processor for ski resort comparisons.

    Generates ComparisonResult used by both Web UI and Email renderers.
    Guarantees identical content across all output formats.
    """

    @staticmethod
    def run(
        locations: List[SavedLocation],
        time_window: tuple[int, int],
        target_date: "date",
        forecast_hours: int = COMPARE_FORECAST_HOURS,
        profile: Optional["ActivityProfile"] = None,
        official_alerts_enabled: bool = True,
        user_id: Optional[str] = None,
    ) -> ComparisonResult:
        """
        Run comparison for given locations and time window.

        Args:
            locations: List of locations to compare
            time_window: (start_hour, end_hour) tuple
            target_date: Date to forecast for
            forecast_hours: Hours ahead to fetch
            official_alerts_enabled: Issue #1040 — bei False werden die
                #1034-Official-Alert-Quellen fuer keinen der Orte abgefragt
                (strukturell kein Fetch, nicht nur Ausblenden im Rendering).
            user_id: Issue #2234 -- echte Nutzerkennung des Aufrufers fuer
                das Budget-Gate des geteilten Abrufwegs (nie "default").

        Returns:
            ComparisonResult with all metrics for all locations
        """
        from app.config import Settings

        # Issue #347: configurable sunny-hours DNI band (GZ_SUNNY_* env overrides)
        settings = Settings()
        results: List[LocationResult] = []
        start_hour, end_hour = time_window
        ueber_mitternacht = start_hour > end_hour
        if ueber_mitternacht:
            # Issue #3900: der Ausblick beginnt einen Tag spaeter und braucht
            # den Morgen nach seinem dritten Tag.
            forecast_hours += 48

        for loc in locations:
            try:
                # Fetch forecast
                raw_result = fetch_forecast_for_location(
                    loc, forecast_hours, user_id=user_id,
                )

                if raw_result.get("error"):
                    # Fix #1505 (AC-1): der Fetch-Fehler blieb bisher komplett
                    # unprotokolliert -- der Ausblick des Ortes verschwand in
                    # der Mail wortlos UND im Log stand nichts davon. Genau
                    # EINE Meldung je Ort und Lauf: sie entsteht hier in der
                    # Datenschicht, NICHT in den Renderern (die laufen fuer
                    # dieselbe Mail zweimal, HTML + Klartext -- Spec §4).
                    logger.warning(
                        "Ort %s: Ausblick nicht verfuegbar (Fetch-Fehler: %s)",  # i18n-log
                        loc.name, raw_result["error"],
                    )
                    results.append(LocationResult(
                        location=loc,
                        error=raw_result["error"],
                        error_code=raw_result.get("error_code"),
                    ))
                    continue

                # Get raw data
                raw_data = raw_result.get("raw_data", [])

                # Issue #1378: EIN Aufloeser je Ort (utils.timezone), genutzt
                # fuer Fensterauswahl UND Ausblick-Tagesgrenze. Die Renderer
                # loesen dieselbe Zeitzone ueber dieselbe Funktion auf.
                tz = location_tz(loc)
                _by_local_day = [(dp, local_dt(dp.ts, tz).date()) for dp in raw_data]

                # Epic #1301 B4 — Mehrtages-Slice fuer den Ausblick (bis zu 3
                # Kalendertage ab target_date), additiv aus demselben
                # raw_data-Fetch gerettet. Kein zusaetzlicher API-Call: die
                # 96h liegen durch COMPARE_FORECAST_HOURS bereits vor.
                # Issue #1378: ORTS-Kalendertag statt UTC-Kalendertag.
                # Issue #1361 Befund 2 (PO-Vorgabe V1): der Ausblick beginnt
                # NACH dem letzten Kalendertag, den die Stundentabelle im
                # Detail zeigt -- bei einem Fenster ueber Mitternacht
                # (start_hour > end_hour, ADR-0035) sind das ZWEI Tage.
                # Fail-soft: reicht der Vorhersagehorizont nicht mehr fuer
                # drei Folgetage, entstehen weniger Zeilen (kein Crash).
                _last_detail_day = target_date
                if ueber_mitternacht:
                    _last_detail_day = target_date + timedelta(days=1)
                _outlook_days = sorted(
                    {d for _dp, d in _by_local_day if d > _last_detail_day}
                )[:3]
                _outlook_days = _vollstaendige_ausblickstage(
                    raw_data, _outlook_days, time_window, tz, loc.name)
                # Issue #3900: bei einem Fenster ueber Mitternacht gehoert der
                # Morgen nach dem letzten Ausblickstag noch zu dessen Zeile.
                _folgemorgen = (
                    _outlook_days[-1] + timedelta(days=1)
                    if ueber_mitternacht and _outlook_days else None
                )
                outlook_hourly_data = [
                    dp for dp, d in _by_local_day if d in _outlook_days
                    or (d == _folgemorgen and local_dt(dp.ts, tz).hour <= end_hour)
                ]
                if not outlook_hourly_data:
                    # Fix #1505 (AC-2): erfolgreicher Fetch, aber kein
                    # Datenpunkt in den drei Ausblickstagen (z.B. erschoepfter
                    # Vorhersagehorizont). Bisher fiel der Ausblick des Ortes
                    # dafuer wortlos aus der Mail; der Empfaenger sah eine
                    # unerklaerte Leerstelle, das Log gar nichts.
                    logger.warning(
                        "Ort %s: kein Ausblick — keine Daten in den naechsten "  # i18n-log
                        "3 Tagen", loc.name,
                    )

                # Filter by target date and time window (Issue #1361/#1372
                # S1b: inkl. Mitternachts-Uebergang, AC-3).
                # Window length (inclusive) drives the sunshine SHARE bonus (#366)
                window_hours = (
                    end_hour - start_hour + 1 if start_hour <= end_hour
                    else (24 - start_hour) + end_hour + 1
                )
                filtered_data = _filter_by_target_date_and_window(
                    raw_data, target_date, start_hour, end_hour, tz,
                )

                # Calculate metrics from filtered data
                metrics: Dict[str, Any] = {}

                if filtered_data:
                    # Temperature
                    temps = [dp.t2m_c for dp in filtered_data if dp.t2m_c is not None]
                    if temps:
                        metrics["temp_min"] = min(temps)
                        metrics["temp_max"] = max(temps)

                    # Wind
                    winds = [dp.wind10m_kmh for dp in filtered_data if dp.wind10m_kmh is not None]
                    if winds:
                        metrics["wind_max"] = max(winds)

                    # Gusts
                    gusts = [dp.gust_kmh for dp in filtered_data if dp.gust_kmh is not None]
                    if gusts:
                        metrics["gust_max"] = max(gusts)

                    # Wind direction (circular average)
                    wind_dirs = [dp.wind_direction_deg for dp in filtered_data if dp.wind_direction_deg is not None]
                    if wind_dirs:
                        # Circular mean for directions
                        import math
                        sin_sum = sum(math.sin(math.radians(d)) for d in wind_dirs)
                        cos_sum = sum(math.cos(math.radians(d)) for d in wind_dirs)
                        avg_dir = math.degrees(math.atan2(sin_sum, cos_sum))
                        metrics["wind_direction_avg"] = int(avg_dir) % 360

                    # Wind chill
                    wc = [dp.wind_chill_c for dp in filtered_data if dp.wind_chill_c is not None]
                    if wc:
                        metrics["wind_chill_min"] = min(wc)
                        metrics["wind_chill_max"] = max(wc)

                    # Flag: is location above low clouds? (elevation >= 2500m)
                    metrics["above_low_clouds"] = (
                        loc.elevation_m is not None
                        and loc.elevation_m >= HOCHLAGE_SCHWELLE_M
                    )

                    # Sonnenstunden: Use WeatherMetricsService (Single Source of Truth)
                    metrics["sunny_hours"] = WeatherMetricsService.calculate_sunny_hours(
                        filtered_data, settings=settings
                    )

                    # Bewoelkung + Wolkenlage -- Issue #1392: kanonische
                    # Tages-Auswertung (summarize_points(), rundet) statt eigener
                    # Mittelung, damit Compare- und Trip-Pfad fuer denselben
                    # Stundensatz denselben Wert liefern. Issue #3106: die
                    # Stundenwerte tragen bereits die wirksame Bewoelkung
                    # (Normalisierung, ADR-0122) -- hier wird nur gemittelt.
                    tages_summary = summarize_points(filtered_data)
                    if tages_summary is not None:
                        if tages_summary.cloud_avg_pct is not None:
                            metrics["cloud_avg"] = tages_summary.cloud_avg_pct
                        if tages_summary.cloud_low_avg_pct is not None:
                            metrics["cloud_low_avg"] = tages_summary.cloud_low_avg_pct
                        if tages_summary.cloud_mid_avg_pct is not None:
                            metrics["cloud_mid_avg"] = tages_summary.cloud_mid_avg_pct
                        if tages_summary.cloud_high_avg_pct is not None:
                            metrics["cloud_high_avg"] = tages_summary.cloud_high_avg_pct

                    # Issue #1285: Tages-Aggregate fuer Regen/Sicht/UV. Regeln
                    # kanonisch aus dem Trip-Pfad (WeatherMetricsService:
                    # Regen SUM, Sicht MIN, UV MAX) -- dieselbe Wetterlage muss
                    # im Vergleich denselben Tageswert ergeben wie im Briefing.
                    precips = [dp.precip_1h_mm for dp in filtered_data if dp.precip_1h_mm is not None]
                    if precips:
                        metrics["precip_sum_mm"] = sum(precips)
                    vis = [dp.visibility_m for dp in filtered_data if dp.visibility_m is not None]
                    if vis:
                        metrics["visibility_min_m"] = min(vis)
                    uvs = [dp.uv_index for dp in filtered_data if dp.uv_index is not None]
                    if uvs:
                        metrics["uv_index_max"] = max(uvs)

                # Snow data
                snow_depth = raw_result.get("snow_depth_cm")
                snow_new = raw_result.get("snow_new_cm")  # #3902: None statt 0
                metrics["snow_depth_cm"] = snow_depth
                metrics["snow_new_cm"] = snow_new

                # Thunder/CAPE/PoP for wandern scoring
                thunder_levels = [dp.thunder_level for dp in filtered_data if dp.thunder_level is not None]
                if thunder_levels:
                    # Issue #1474 Adversary-Folgeaudit: die vormals lokale
                    # {NONE,MED,HIGH}-Kopie kannte LOW nicht -- ``.get(x, 0)``
                    # gab LOW denselben Rang wie NONE. Bei gemischten Punkten
                    # (NONE + LOW im selben Fenster) gewann bei Gleichstand der
                    # chronologisch ERSTE Punkt -- meldete je nach Datenlage
                    # NONE statt LOW. thunder_ordinal() ist die geteilte
                    # Sortier-Skala (NONE=0 < LOW=1 < MED=2 < HIGH=3).
                    from output.metric_format import thunder_ordinal
                    metrics["thunder_level"] = max(thunder_levels, key=thunder_ordinal)
                pops = [dp.pop_pct for dp in filtered_data if dp.pop_pct is not None]
                if pops:
                    metrics["pop_max_pct"] = max(pops)

                # Calculate score (profile-aware)
                effective_profile = profile or getattr(loc, 'activity_profile', None)
                score = calculate_score(metrics, profile=effective_profile, window_hours=window_hours)

                # Issue #1034 — amtliche Warnungen, additiv, nur im Erfolgszweig.
                # Issue #1040: strukturell kein Fetch bei official_alerts_enabled=False.
                official_alert_query = None
                if official_alerts_enabled:
                    try:
                        official_alerts, official_alerts_unavailable, official_alert_query = (
                            fetch_location_official_alerts(loc.lat, loc.lon)
                        )
                    except Exception:
                        logger.warning(
                            "comparison_engine: official_alerts nicht ladbar — "  # i18n-log
                            "Alerts fuer diesen Ort deaktiviert", exc_info=True,
                        )
                        official_alerts = []
                        # Issue #1349: unerwarteter Fehler -> sicherheitsseitig als
                        # Ausfall werten (analog trip_report_scheduler.py:810-812).
                        official_alerts_unavailable = True
                else:
                    official_alerts = []
                    official_alerts_unavailable = False

                results.append(LocationResult(
                    location=loc,
                    score=score,
                    official_alerts=official_alerts,
                    official_alerts_unavailable=official_alerts_unavailable,
                    official_alert_query=official_alert_query,
                    snow_depth_cm=snow_depth,
                    snow_new_cm=snow_new,
                    temp_min=metrics.get("temp_min"),
                    temp_max=metrics.get("temp_max"),
                    wind_max=metrics.get("wind_max"),
                    wind_direction_avg=metrics.get("wind_direction_avg"),
                    gust_max=metrics.get("gust_max"),
                    wind_chill_min=metrics.get("wind_chill_min"),
                    wind_chill_max=metrics.get("wind_chill_max"),
                    cloud_avg=metrics.get("cloud_avg"),
                    cloud_low_avg=metrics.get("cloud_low_avg"),
                    cloud_mid_avg=metrics.get("cloud_mid_avg"),
                    cloud_high_avg=metrics.get("cloud_high_avg"),
                    above_low_clouds=metrics.get("above_low_clouds", False),
                    sunny_hours=metrics.get("sunny_hours"),
                    # Issue #1285: thunder_level und pop_max_pct wurden hier
                    # schon immer berechnet (s.o.), aber beim Bau des
                    # LocationResult verworfen -- reiner Verdrahtungs-Fix.
                    precip_sum_mm=metrics.get("precip_sum_mm"),
                    thunder_level_max=metrics.get("thunder_level"),
                    visibility_min_m=metrics.get("visibility_min_m"),
                    uv_index_max=metrics.get("uv_index_max"),
                    pop_max_pct=metrics.get("pop_max_pct"),
                    hourly_data=filtered_data,
                    outlook_hourly_data=outlook_hourly_data,
                    forecast_meta=raw_result.get("forecast_meta"),
                ))

            except Exception as e:
                # Fix #1505 (AC-1): zweiter, bisher ebenfalls unprotokollierter
                # Weg zu `LocationResult(error=...)` -- gleiche Meldung wie beim
                # strukturierten Fetch-Fehler, damit beide Ursachen im Log
                # gleich aussehen.
                logger.warning(
                    "Ort %s: Ausblick nicht verfuegbar (Fetch-Fehler: %s)",  # i18n-log
                    loc.name, e,
                )
                results.append(LocationResult(
                    location=loc,
                    error=_abruf_fehlertext(str(e), user_id),
                ))

        # Issue #1359 Scheibe 2: keine Score-Sortierung mehr — `results` entsteht
        # bereits in der Reihenfolge des `locations`-Arguments (= konfigurierte
        # Orts-Reihenfolge). `score` bleibt berechnet, wird aber nicht sortiert.

        return ComparisonResult(
            locations=results,
            time_window=time_window,
            target_date=target_date,
        )


def fetch_forecast_for_location(
    loc: SavedLocation,
    hours: int = COMPARE_FORECAST_HOURS,
    settings: Optional["Settings"] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch forecast for a location and extract all available metrics.

    Issue #347: optional ``settings`` is passed through to
    ``calculate_sunny_hours`` so custom DNI bands can be used; ``None`` -> defaults.
    Issue #2234: Abruf ueber den geteilten Segment-Weg (Cache, Single-Flight,
    Budget-Gate); ``user_id`` bucht beim ausloesenden Nutzer.
    """
    result: Dict[str, Any] = {
        "location": loc,
        "error": None,
        "forecast_hours": hours,
        "snow_source": None,  # Track where snow data comes from
    }

    try:
        forecast, fetch_error, fehler_code = _fetch_compare_series(loc, hours, user_id)
        if fetch_error is not None:
            result["error"] = fetch_error
            result["error_code"] = fehler_code
            result["score"] = 0
            return result
        # Issue #1563: Herkunft je Ort (Vertretungshinweis im Ortsvergleich).
        result["forecast_meta"] = forecast.meta

        # Fetch snow data from Bergfex if slug is available
        if loc.bergfex_slug:
            try:
                scraper = BergfexScraper()
                snow_report = scraper.get_snow_report(loc.bergfex_slug)
                if snow_report.snow_depth_mountain_cm is not None:
                    result["snow_depth_cm"] = snow_report.snow_depth_mountain_cm
                    result["snow_depth_valley_cm"] = snow_report.snow_depth_valley_cm
                    result["snow_condition"] = snow_report.snow_condition
                    result["snow_source"] = "bergfex"
            except Exception:
                pass  # Fall back to SNOWGRID if Bergfex fails

        # Extract all available metrics from forecast data
        if forecast.data:
            # Store raw data for hourly display
            result["raw_data"] = forecast.data

            # Time range
            timestamps = [dp.ts for dp in forecast.data]
            if timestamps:
                result["forecast_start"] = min(timestamps)
                result["forecast_end"] = max(timestamps)
                result["data_points"] = len(timestamps)

            # Temperature
            temps = [dp.t2m_c for dp in forecast.data if dp.t2m_c is not None]
            if temps:
                result["temp_min"] = min(temps)
                result["temp_max"] = max(temps)
                result["temp_avg"] = sum(temps) / len(temps)

            # Wind
            winds = [dp.wind10m_kmh for dp in forecast.data if dp.wind10m_kmh is not None]
            if winds:
                result["wind_min"] = min(winds)
                result["wind_max"] = max(winds)
                result["wind_avg"] = sum(winds) / len(winds)

            # Gusts
            gusts = [dp.gust_kmh for dp in forecast.data if dp.gust_kmh is not None]
            if gusts:
                result["gust_min"] = min(gusts)
                result["gust_max"] = max(gusts)

            # Cloud layers (from Open-Meteo) -- Issue #1392: kanonische
            # Tages-Auswertung statt eigener Mittelung (s. Kommentar oben in
            # ComparisonEngine.run()).
            cloud_layers_summary = summarize_points(forecast.data)
            if cloud_layers_summary is not None:
                if cloud_layers_summary.cloud_low_avg_pct is not None:
                    result["cloud_low_avg"] = cloud_layers_summary.cloud_low_avg_pct
                if cloud_layers_summary.cloud_mid_avg_pct is not None:
                    result["cloud_mid_avg"] = cloud_layers_summary.cloud_mid_avg_pct
                if cloud_layers_summary.cloud_high_avg_pct is not None:
                    result["cloud_high_avg"] = cloud_layers_summary.cloud_high_avg_pct

            # Precipitation
            precips = [dp.precip_1h_mm for dp in forecast.data if dp.precip_1h_mm is not None]
            if precips:
                result["precip_mm"] = sum(precips)

            # Snow accumulation (max value = total new snow)
            snow_accs = [dp.snow_new_acc_cm for dp in forecast.data if dp.snow_new_acc_cm is not None]
            if snow_accs:
                result["snow_new_cm"] = max(snow_accs)
            else:
                result["snow_new_cm"] = None  # #3902: ohne Datenpunkt "ohne Wert", nie 0

            # Current snow depth - use Bergfex if available, otherwise SNOWGRID
            if "snow_depth_cm" not in result:
                snow_depths = [dp.snow_depth_cm for dp in forecast.data if dp.snow_depth_cm is not None]
                if snow_depths:
                    result["snow_depth_cm"] = snow_depths[0]  # Current snapshot
                    result["snow_source"] = "snowgrid"

            # Snow Water Equivalent
            swe_values = [dp.swe_kgm2 for dp in forecast.data if dp.swe_kgm2 is not None]
            if swe_values:
                result["swe_kgm2"] = swe_values[0]

            # Snowfall limit (Schneefallgrenze)
            snowlimits = [dp.snowfall_limit_m for dp in forecast.data if dp.snowfall_limit_m is not None]
            if snowlimits:
                result["snowfall_limit_min"] = min(snowlimits)
                result["snowfall_limit_max"] = max(snowlimits)
                result["snowfall_limit_avg"] = int(sum(snowlimits) / len(snowlimits))

            # Wind chill (gefühlte Temperatur)
            wind_chills = [dp.wind_chill_c for dp in forecast.data if dp.wind_chill_c is not None]
            if wind_chills:
                result["wind_chill_min"] = min(wind_chills)
                result["wind_chill_max"] = max(wind_chills)
                result["wind_chill_avg"] = sum(wind_chills) / len(wind_chills)

            # Humidity
            humidities = [dp.humidity_pct for dp in forecast.data if dp.humidity_pct is not None]
            if humidities:
                result["humidity_min"] = min(humidities)
                result["humidity_max"] = max(humidities)
                result["humidity_avg"] = int(sum(humidities) / len(humidities))

            # Pressure
            pressures = [dp.pressure_msl_hpa for dp in forecast.data if dp.pressure_msl_hpa is not None]
            if pressures:
                result["pressure_min"] = min(pressures)
                result["pressure_max"] = max(pressures)
                result["pressure_avg"] = sum(pressures) / len(pressures)

            # Freezing level
            freezing = [dp.freezing_level_m for dp in forecast.data if dp.freezing_level_m is not None]
            if freezing:
                result["freezing_level_min"] = min(freezing)
                result["freezing_level_max"] = max(freezing)
                result["freezing_level_avg"] = int(sum(freezing) / len(freezing))

            # Visibility
            visibility = [dp.visibility_m for dp in forecast.data if dp.visibility_m is not None]
            if visibility:
                result["visibility_min"] = min(visibility)
                result["visibility_max"] = max(visibility)
                result["visibility_avg"] = int(sum(visibility) / len(visibility))

            # Sunny hours: Use WeatherMetricsService (Single Source of Truth)
            from app.config import Settings
            result["sunny_hours"] = WeatherMetricsService.calculate_sunny_hours(
                forecast.data, settings=settings or Settings()
            )

        result["score"] = calculate_score(result, profile=getattr(loc, 'activity_profile', None) if 'loc' in dir() else None)

    except Exception as e:
        result["error"] = _abruf_fehlertext(str(e) or type(e).__name__, user_id)
        result["score"] = 0

    return result
