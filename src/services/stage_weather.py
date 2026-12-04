"""
Service: compute_stage_weather -- Etappen-Wetter + Risiko-Zusammenfassung.

Slice R1 von Issue #1212 (ADR-0015). Spiegelt den Go-Handler
`StagesWeatherHandler` (internal/handler/stage_weather.go) fachlich, nutzt
Issue #3260 S3b2: die Pille bewertet aus der Abo-Ampel des Trips mit
derselben Funktion wie der Stunden-Risikopunkt des Briefings
(``metric_format.zeilen_stufe``) und liefert ``green|yellow|orange|red``.

Spec: docs/specs/modules/stage_weather_python_endpoint.md,
docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md
"""
from __future__ import annotations

import contextvars
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date as date_type
from typing import TYPE_CHECKING, Optional

from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
from app.day_window import resolve_configured_window
from app.metric_catalog import build_default_display_config, get_metric
from app.models import SegmentWeatherData
from output.metric_format import zeilen_stufe
from output.renderers.day_window import segment_window_points
from services.report_config_resolver import resolve_trip_view, trip_enabled_reports
from services.segment_weather import SegmentWeatherService
from services.trip_segments import convert_trip_to_segments
from services.weather_metrics import aggregate_stage
from services.trip_day import display_tz
from services.windrichtung import segment_peilung_deg, zeilen_wert_kmh
from utils.timezone import local_dt

if TYPE_CHECKING:
    from zoneinfo import ZoneInfo

    from app.trip import Trip
    from providers.base import WeatherProvider

logger = logging.getLogger(__name__)

_STUFEN = ("green", "yellow", "orange", "red")


def _segments_for_stage(trip: "Trip", stage) -> list:
    """Segmente einer einzelnen Stage, isoliert von Datums-Kollisionen.

    `convert_trip_to_segments` sucht intern die Stage per
    `trip.get_stage_for_date` -- bei mehreren Stages mit identischem Datum
    (Randfall) waere sonst die FALSCHE (erste) Stage getroffen. Ein
    Scoped-Trip mit nur dieser einen Stage macht die Zuordnung eindeutig.
    """
    if not stage.date:
        return []
    from app.trip import Trip as _Trip

    scoped_trip = _Trip(
        id=trip.id, name=trip.name, stages=[stage], activity=trip.activity,
        tempo=trip.tempo,  # Issue #3196: Tempo im Scoped-Trip mitgeben
    )
    return convert_trip_to_segments(scoped_trip, stage.date)


def _fetch_one(
    service: SegmentWeatherService, segment, user_id: str,
) -> Optional[SegmentWeatherData]:
    """Fetch Wetter fuer ein Segment; Fehler killen nur dieses Segment."""
    try:
        return service.fetch_segment_weather(
            segment, enrich_ensemble=False, user_id=user_id,
        )
    except Exception:  # noqa: BLE001 -- pro Segment fangen, andere nicht killen
        return None


def _derive_is_day(
    weather_list: list[SegmentWeatherData], stage_date: date_type, tz: "ZoneInfo",
) -> Optional[int]:
    """Tag/Nacht der Etappe aus den Stundenwerten ihres ORTStags (ADR-0044,
    #3546): ``tz`` ist Pflicht, damit kein Aufrufer still auf UTC faellt."""
    any_flag = False
    saw_day = False
    for sw in weather_list:
        if sw.timeseries is None:
            continue
        for pt in sw.timeseries.data:
            if local_dt(pt.ts, tz).date() != stage_date or pt.is_day is None:
                continue
            any_flag = True
            if pt.is_day == 1:
                saw_day = True
    if not any_flag:
        return None
    return 1 if saw_day else 0


def _pillen_felder(trip: "Trip") -> list[tuple[str, str]]:
    """(col_key, dp_field) der Metriken, die das Briefing der Etappe zeigt:
    Morgen-Briefing, ist es aus, das erste eingeschaltete (#3260 S3b2)."""
    rc = trip.report_config
    aktiv = trip_enabled_reports(rc)
    dc = trip.display_config or build_default_display_config()
    view = resolve_trip_view(rc, dc, aktiv[0] if aktiv else "morning")
    felder = []
    dropped: list[str] = []
    for row in view.email or ():
        try:
            metric = get_metric(row.metric_id)
        except KeyError:
            dropped.append(row.metric_id)
            continue
        if row.enabled and metric.selectable:
            felder.append((metric.col_key, metric.dp_field))
    if dropped:
        logger.warning(
            "_pillen_felder: %s ohne Eintrag im zentralen Register -- Groesse "
            "faerbt die Etappen-Pille nicht (vgl. #1405, #3260 S3b2)",
            dropped,
        )
    return felder


def _stage_stufe(trip: "Trip", stage, weather_list: list) -> str:
    """Issue #3260 S3b2: schlechteste Farbe des Stunden-Risikopunkts, den das
    Briefing der Etappe zeigt -- Abo-Ampel mit Bezug, Tagesfenster und
    Stundenpunkte wie im Briefing, Bewertung ``zeilen_stufe``. Ohne Zeilen
    ``green``. ``weather_list`` traegt die urspruengliche Segmentliste
    (Index-Semantik von ``segment_window_points``)."""
    # Bezug wie der Briefing-Pfad (trip_report.py:195); wirkt erst, wenn relative Metriken bewertet werden.
    ampel = ampel_mit_bezug(resolve_ampel(trip), bezug_fuer(stage))
    rc = trip.report_config
    start_h, end_h = resolve_configured_window(
        getattr(rc, "day_window_start_hour", None), getattr(rc, "day_window_end_hour", None))
    tz = display_tz(trip, stage.date)
    felder = _pillen_felder(trip)
    worst = "green"
    for idx, sw in enumerate(weather_list):
        if sw is None:
            continue
        peilung = segment_peilung_deg(sw.segment)
        for dp in segment_window_points(weather_list, idx, tz, start_h, end_h):
            row = {col: getattr(dp, feld, None) for col, feld in felder}
            unerwuenscht = zeilen_wert_kmh(ampel, dp, peilung)
            if unerwuenscht is not None:
                row["_wind_unerwuenscht_kmh"] = unerwuenscht
            worst = max(worst, zeilen_stufe(row, ampel=ampel), key=_STUFEN.index)
    return worst


def _compute_one_stage(trip: "Trip", stage, segments: list, weather_list: list) -> Optional[dict]:
    if not stage.date or not stage.waypoints or not segments:
        return None

    ok = [w for w in weather_list if w is not None and not w.has_error]
    if not ok:
        return None

    try:
        summary = aggregate_stage(ok)
    except ValueError:
        return None

    weather_summary = {
        "temp_min_c": summary.temp_min_c,
        "temp_max_c": summary.temp_max_c,
        "wind_max_kmh": summary.wind_max_kmh,
        "precip_mm": summary.precip_sum_mm,
        "wmo_code": summary.dominant_wmo_code,
        "is_day": _derive_is_day(ok, stage.date, display_tz(trip, stage.date)),
    }
    return {"weather_summary": weather_summary, "risk": _stage_stufe(trip, stage, weather_list)}


def compute_stage_weather(
    trip: "Trip", provider: "WeatherProvider", *, user_id: str,
) -> dict[str, Optional[dict]]:
    """Pro Stage in trip.stages: Wetter-Summary + Risiko (green/yellow/orange/red).

    Leere Stage-ID -> Stage komplett uebersprungen. Fail-soft -> None bei
    fehlendem Datum, 0 Waypoints, keinen Segmenten oder falls alle Segment-
    Fetches scheitern. Segmente werden PARALLEL (ThreadPoolExecutor) ueber
    alle Stages hinweg gefetcht (Regel 10/Confidence bewusst nicht gefetcht --
    siehe Spec Known Limitations).
    """
    return compute_stage_weather_mit_status(trip, provider, user_id=user_id)[0]


def _gedrosselt(sw: Optional[SegmentWeatherData]) -> bool:
    return sw is not None and sw.has_error and sw.error_message == "budget_throttled"


def compute_stage_weather_mit_status(
    trip: "Trip", provider: "WeatherProvider", *, user_id: str,
) -> tuple[dict[str, Optional[dict]], list[str]]:
    """Wie ``compute_stage_weather``, zusaetzlich die Etappen, fuer die das
    Abruf-Kontingent mindestens einen Abschnitt abgelehnt hat (ADR-0117).
    Eine solche Etappe liefert ``None`` statt einer Bewertung aus
    unvollstaendigen Daten -- nichts wird still aus Teilen zusammengesetzt."""
    stages = [s for s in trip.stages if s.id != ""]

    # F001 (Adversary, Issue #1212): Segmentbildung kann pro Stage werfen
    # (z.B. Waypoint mit lat/lon=None -> TypeError in haversine_km). Ein
    # Fehler in EINER Stage darf die anderen Stages nicht mitreissen --
    # daher pro Stage isoliert fangen, betroffene Stage sofort auf None.
    segments_by_stage: dict[str, list] = {}
    broken_stages: set[str] = set()
    for stage in stages:
        try:
            segments_by_stage[stage.id] = _segments_for_stage(trip, stage)
        except Exception:  # noqa: BLE001 -- pro Stage fangen, andere nicht killen
            logger.warning(
                "compute_stage_weather: Segmentbildung fuer Stage %r fehlgeschlagen", stage.id,
                exc_info=True,
            )
            segments_by_stage[stage.id] = []
            broken_stages.add(stage.id)

    # Eigene Cache-Instanz je Stage: der Cache-Key basiert nur auf
    # segment_id+Zeitfenster (nicht Koordinaten) -- bei Stages mit
    # identischem Datum/identischen Ankunftszeiten wuerde ein geteilter
    # Cache sonst falsche Segment-Daten zwischen Stages verwechseln.
    services_by_stage = {stage.id: SegmentWeatherService(provider) for stage in stages}

    flat = [(stage.id, seg) for stage in stages for seg in segments_by_stage[stage.id]]
    fetched: list[Optional[SegmentWeatherData]] = [None] * len(flat)
    if flat:
        with ThreadPoolExecutor(max_workers=min(len(flat), 8)) as executor:
            future_to_idx = {
                # ADR-0117: copy_context traegt die Markierung einer
                # interaktiven Anfrage in die Arbeiter.
                executor.submit(
                    contextvars.copy_context().run,
                    _fetch_one, services_by_stage[stage_id], seg, user_id,
                ): idx
                for idx, (stage_id, seg) in enumerate(flat)
            }
            for future, idx in future_to_idx.items():
                fetched[idx] = future.result()

    weather_by_stage: dict[str, list] = {stage.id: [] for stage in stages}
    for (stage_id, _), sw in zip(flat, fetched):
        weather_by_stage[stage_id].append(sw)

    results: dict[str, Optional[dict]] = {}
    gedrosselt = [s.id for s in stages if any(_gedrosselt(w) for w in weather_by_stage[s.id])]
    for stage in stages:
        if stage.id in broken_stages or stage.id in gedrosselt:
            results[stage.id] = None
            continue
        try:
            results[stage.id] = _compute_one_stage(
                trip, stage, segments_by_stage[stage.id], weather_by_stage[stage.id]
            )
        except Exception:  # noqa: BLE001 -- pro Stage fangen, andere nicht killen
            logger.warning(
                "compute_stage_weather: Pro-Stage-Pipeline fuer Stage %r fehlgeschlagen", stage.id,
                exc_info=True,
            )
            results[stage.id] = None
    return results, gedrosselt
