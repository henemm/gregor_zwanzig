"""Geteiltes Tagesfenster 04:00-19:00 fuer die vier Kurzform-Kanaele.

SPEC: docs/specs/modules/sms_daywindow_aggregation.md (Epic #1319, Scheibe A)
Bug:  #1317 - Gewitter nach Ankunft fehlte in SMS/Kurzzusammenfassung/
      Kopf-Pille/Telegram-Fusszeile, obwohl die Detailtabelle "Nacht am Ziel"
      es zeigt.

Eine einzige Implementierung, von allen vier Kanaelen konsumiert (ADR-0025-
Konsistenz, Anti-Pattern #874/#1275: nie viermal unabhaengig nachbauen).
DAY_WINDOW_START_HOUR/DAY_WINDOW_END_HOUR sind benannte Konstanten, die
Scheibe B durch einen konfigurierbaren Wert ersetzt.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from app.models import ForecastDataPoint, NormalizedTimeseries, SegmentWeatherData
from utils.timezone import local_dt, local_hour

# #1498 (Fall 2): Konstanten + Aufloesung wohnen jetzt renderer-neutral in
# app/day_window.py (der Zeitplaner braucht sie, darf aber nichts aus
# `output` ziehen). Re-Export hier haelt alle bestehenden Importe gueltig.
from app.day_window import (  # noqa: F401  (Re-Export)
    DAY_WINDOW_END_HOUR,
    DAY_WINDOW_START_HOUR,
    display_end_time,
    resolve_configured_window,
)


def _max_optional(values: Sequence[Optional[float]]) -> Optional[float]:
    present = [v for v in values if v is not None]
    return max(present) if present else None


def _merge_hour(dps: list[ForecastDataPoint]) -> ForecastDataPoint:
    """Merge alle Datenpunkte derselben Ortszeit-Stunde zu EINEM Punkt.

    Höchstwert je Metrik (analog ``sms_trip._dedup_by_hour``), damit eine
    Ueberschneidung an der Ankunftsstunde (Segment inklusive, Nacht-Fenster
    beginnt bei ihr) das staerkere Signal behaelt statt es zu verlieren.
    """
    if len(dps) == 1:
        return dps[0]
    # Issue #1391/#1392 F001 (Adversary): lazy statt Modulkopf-Import.
    # `output.metric_format` importierte frueher (fuer einen inzwischen
    # entfernten toten `tone_css`-Re-Export) die `output.renderers.email`-
    # Paketkette, die WIEDER dieses Modul importierte -- ein Selbstbezug
    # innerhalb des `output`-Pakets. Die eigentliche Ursache ist behoben
    # (der Re-Export ist weg), dieser lazy Import bleibt trotzdem als
    # zusaetzliche Absicherung: derselbe Import-Stil, den
    # `WeatherMetricsService._compute_thunder_level` fuer `max_thunder`
    # schon verwendet, verhindert, dass der naechste Modulkopf-Import
    # irgendwo in der Renderer-Kette dieselbe Falle wieder aufreisst.
    from output.metric_format import (
        max_thunder, thunder_ordinal, union_of_max_carriers,
    )
    base = max(
        dps,
        key=lambda dp: (
            thunder_ordinal(dp.thunder_level),
            dp.precip_1h_mm or 0.0,
            dp.gust_kmh or 0.0,
        ),
    )
    return dataclasses.replace(
        base,
        thunder_level=max_thunder(dp.thunder_level for dp in dps),
        # Issue #1680 S2: die Traegerliste MUSS wie die Stufe ueber alle
        # Punkte der Stunde neu gebildet werden. Ohne diesen Override kam sie
        # unveraendert von `base` -- also von GENAU EINEM Punkt mit
        # Hoechststufe, ausgewaehlt ueber einen fuer die Herkunft sachfremden
        # Tie-Break (Niederschlag, dann Boeen). Erreichbar an der
        # Ankunftsstunde, wo sich Segment- und Nachtfenster ueberschneiden
        # (s. Docstring oben) -- die Kurzzusammenfassung nannte dort nur eine
        # von zwei tragenden Zutaten, entgegen der PO-Auslegung (ii).
        thunder_level_signals=union_of_max_carriers(
            (dp.thunder_level, getattr(dp, "thunder_level_signals", None))
            for dp in dps
        ),
        precip_1h_mm=_max_optional([dp.precip_1h_mm for dp in dps]),
        pop_pct=_max_optional([dp.pop_pct for dp in dps]),
        wind10m_kmh=_max_optional([dp.wind10m_kmh for dp in dps]),
        gust_kmh=_max_optional([dp.gust_kmh for dp in dps]),
        thunder_gap=stunde_ist_luecke(dps),  # Issue #3909 (AC-11)
    )


def ankunft_ohne_luecke(
    points: list[ForecastDataPoint], segments: Sequence[SegmentWeatherData],
    night_weather: Optional[NormalizedTimeseries], tz: ZoneInfo,
) -> list[ForecastDataPoint]:
    """Issue #3909 (AC-11): die Ankunftsstunde der Etappentabelle ist nur Luecke,
    wenn auch der Nachtpunkt derselben Stunde Luecke traegt (Regel von
    ``_merge_hour``); belegt ihn die Nacht, faellt ``thunder_gap`` weg."""
    if night_weather is None or not segments:
        return points

    def stunde(dp_ts: datetime) -> tuple:
        ort = local_dt(dp_ts, tz)
        return ort.date(), ort.hour

    ankunft = stunde(display_end_time(segments[-1].segment))
    nacht = [dp for dp in night_weather.data if stunde(dp.ts) == ankunft]
    if not nacht:
        return points
    return [dataclasses.replace(dp, thunder_gap=stunde_ist_luecke([dp, *nacht]))
            if stunde(dp.ts) == ankunft else dp for dp in points]


def stunde_ist_luecke(punkte) -> bool:
    """Issue #3909 (AC-11): EINE Regel fuer Tabelle, Tagesfenster und Satz -- eine
    Ortsstunde ist Gewitterluecke genau dann, wenn ALLE ihre Punkte ``thunder_gap``
    tragen; hat einer einen echten Wert, ist die Stunde belegt."""
    return all(getattr(dp, "thunder_gap", False) for dp in punkte)


def luecken_stunden(punkte, tz: ZoneInfo) -> dict:
    """``{Ortsdatum: [Ortsstunden]}`` der Luecken nach ``stunde_ist_luecke`` (#3909)."""
    gruppen: dict = {}
    for dp in punkte:
        ort = local_dt(dp.ts, tz)
        gruppen.setdefault((ort.date(), ort.hour), []).append(dp)
    tage: dict = {}
    for (tag, stunde), dps in sorted(gruppen.items()):
        if stunde_ist_luecke(dps):
            tage.setdefault(tag, []).append(stunde)
    return tage


def _in_hour_window(h: int, start_h: int, end_h: int) -> bool:
    """Stunde ``h`` im inklusiven Stundenband (auch ueber Mitternacht)."""
    return (start_h <= h <= end_h) if start_h <= end_h else (h >= start_h or h <= end_h)


def segment_window_points(
    segments: Sequence[SegmentWeatherData],
    idx: int,
    tz: ZoneInfo,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> list[ForecastDataPoint]:
    """Stundenpunkte des Etappenteils ``segments[idx]`` im Tagesfenster (#3091).

    EINE Regel fuer den Segment-Anteil des Tagesfensters: Ueberblickswerte
    (``build_day_window_points``) UND Stundenzeilen der Etappentabellen
    (Mail, Telegram) lesen hier. Der ERSTE Teil beginnt am Fensterstart (die
    volle Tages-Zeitreihe liegt vor, segment_weather.py:164-166), jeder Teil
    endet an seiner Anzeige-Ende-Stunde (#1599), und alles wird auf das
    Tagesfenster ``start_hour..end_hour`` (inklusiv, auch ueber Mitternacht)
    begrenzt. Fehlerhafte/leere Teile liefern ``[]``.
    """
    seg = segments[idx]
    ts = seg.timeseries
    if seg.has_error or ts is None or not ts.data:
        return []
    seg_start_h = local_hour(seg.segment.start_time, tz)
    start_h = start_hour if idx == 0 else seg_start_h
    # Issue #1599: Anzeige-Ende, nicht die (seit #1599 eine Stunde spaetere)
    # Alarm-Obergrenze des Ziel-Segments.
    end_h = local_hour(display_end_time(seg.segment), tz)
    # #3091 (F001): Mitternachtsueberlauf NUR bei einer echten Mitternachts-
    # etappe (Segmentstart > Segmentende). Beginnt das Fenster nach der
    # Ankunft (start_h > end_h bei normaler Etappe), ist das Segment-Band leer
    # -- keine Phantomstunden nach der Ankunft.
    seg_wraps = seg_start_h > end_h
    out: list[ForecastDataPoint] = []
    for dp in ts.data:
        h = local_hour(dp.ts, tz)
        if seg_wraps:
            in_seg = _in_hour_window(h, start_h, end_h)
        elif idx == 0:
            # Erster Teil: beginnt am Fensterstart (volle Tages-Zeitreihe liegt
            # vor) -- die untere Grenze setzt allein das Fenster (Clip unten);
            # nach oben begrenzt die Ankunft. So bleibt auch ein Fenster ueber
            # Mitternacht (20-10) fuer die Morgenstunden vor der Ankunft wirksam.
            in_seg = h <= end_h
        else:
            in_seg = start_h <= h <= end_h
        if in_seg and _in_hour_window(h, start_hour, end_hour):
            out.append(dp)
    return out


def build_day_window_points(
    segments: Sequence[SegmentWeatherData],
    night_weather: Optional[NormalizedTimeseries],
    tz: ZoneInfo,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> list[ForecastDataPoint]:
    """``(segments, night_weather, tz)`` -> deduplizierte Punktliste 04-19 Uhr.

    Ortsgenau: bis zur Ankunft aus der jeweils zustaendigen Segment-Zeitreihe
    (unveraendertes Wanderzeit-Fenster pro Segment, nur beim ERSTEN Segment
    die untere Grenze auf ``DAY_WINDOW_START_HOUR`` abgesenkt statt
    ``start_h`` — die volle Tages-Zeitreihe liegt dort bereits vor,
    segment_weather.py:164-166). Ab der Ankunftsstunde bis
    ``DAY_WINDOW_END_HOUR`` ausschliesslich aus ``night_weather`` (nicht aus
    der Zeitreihe des letzten Segments — die haengt geografisch am
    Segment-Start, nicht am Zielort). ``night_weather=None`` -> fail-soft,
    reine Segment-Fensterung (AC-9).

    Workflow fix-briefing-grid-and-summary (Kurzform-Tabelle-Datumsfilter):
    der Nacht-Anteil filtert zusaetzlich zur Uhrzeit auch
    nach dem Ankunfts-Kalendertag (Ortszeit) -- analog dem Datumsfilter in
    trip_report.py::_extract_night_rows (Issue #956). Ohne diesen Filter
    kontaminiert ein Datenpunkt eines SPAETEREN Kalendertags mit derselben
    Uhrzeit (z. B. Folgetag 16:00 in einer mehrtaegigen night_weather-
    Zeitreihe) via _merge_hour die heutige Stunde -- die Kurzform behauptet
    dann ein Gewitter-/Regenfenster, das in KEINER gerenderten Tabellenzeile
    auftaucht (die Tabelle filtert bereits korrekt nach Datum). Das Fenster
    endet normalerweise (``start_hour <= end_hour``) am Ankunftstag selbst.

    Issue #1361/#1372 S1b (AC-3): geht das Fenster ueber Mitternacht
    (``start_hour > end_hour``, z. B. 22-2 Uhr), erweitert sich der
    Nacht-Anteil zusaetzlich auf den ARRIVAL-Folgetag bis ``end_hour``
    desselben -- analog ``_extract_night_rows``' ``is_next_day``-Zweig, den
    diese Funktion vorher bewusst nicht brauchte (s. Historie unten).
    """
    if not segments:
        return []

    raw: list[ForecastDataPoint] = []

    for idx in range(len(segments)):
        raw.extend(segment_window_points(segments, idx, tz, start_hour, end_hour))

    wraps = start_hour > end_hour
    if night_weather is not None and night_weather.data:
        arrival_dt = display_end_time(segments[-1].segment)
        arrival_hour = local_hour(arrival_dt, tz)
        # Issue #1402: NIE .astimezone(tz) direkt auf einem naiven dp.ts/
        # arrival_dt aufrufen -- das deutet die Prozess-Zeitzone statt der
        # Hausnorm "naiv = UTC" (#1345). local_dt() geht ueber den zentralen
        # Naiv-Guard (utils.timezone._as_utc).
        arrival_date = local_dt(arrival_dt, tz).date()
        next_date = arrival_date + timedelta(days=1)
        for dp in night_weather.data:
            dp_date = local_dt(dp.ts, tz).date()
            h = local_hour(dp.ts, tz)
            if dp_date == arrival_date:
                # Mitternachts-Fenster (AC-3): am Ankunftstag reicht der
                # Nacht-Anteil bis 23 Uhr (der Rest liegt im Folgetag-Zweig
                # unten); ohne Wrap wie bisher nur bis end_hour.
                upper = 23 if wraps else end_hour
                if arrival_hour <= h <= upper:
                    raw.append(dp)
            elif wraps and dp_date == next_date:
                # Mitternachts-Fenster: der Folgetag-Anteil bis end_hour
                # (analog trip_report.py::_extract_night_rows is_next_day).
                if h <= end_hour:
                    raw.append(dp)
            # kein Wrap + anderer Kalendertag: kein Folgetag-Leck
            # (Kurzform-Tabelle-Datumsfilter, unveraendertes Bestandsverhalten).

    by_hour: dict[int, list[ForecastDataPoint]] = {}
    for dp in raw:
        h = local_hour(dp.ts, tz)
        in_final_window = (start_hour <= h <= end_hour) if not wraps else (h >= start_hour or h <= end_hour)
        if in_final_window:
            by_hour.setdefault(h, []).append(dp)

    return [_merge_hour(by_hour[h]) for h in sorted(by_hour)]


def hiking_field_min_max(
    points: Sequence[ForecastDataPoint], field: str,
) -> Optional[tuple[float, float, datetime]]:
    """``(min_value, max_value, max_ts)`` fuer EIN ``ForecastDataPoint``-Feld aus
    bereits gefensterten Rohpunkten (``build_day_window_points()``, #3091).

    ``max_ts`` bedient sowohl den Mail-Zeitanker (``· Max HH:00``) als auch die
    Telegram-Spitzenstunde (``@{h}``) — EINE Ableitung, zwei Verwendungen statt
    zweier paralleler Berechnungen. ``None``, wenn kein Punkt das Feld traegt
    (Fail-soft-Signal an den Aufrufer, der dann auf seine bisherige Quelle
    zurueckfaellt). Muster wie ``_night_min_of_field()`` (Issue #1410).
    """
    mm = hiking_field_min_max_ts(points, field)
    if mm is None:
        return None
    return mm[0], mm[1], mm[3]


def hiking_field_min_max_ts(
    points: Sequence[ForecastDataPoint], field: str,
) -> Optional[tuple[float, float, datetime, datetime]]:
    """``(min_value, max_value, min_ts, max_ts)`` — Schwesterfunktion von
    ``hiking_field_min_max`` mit Stunde des Minimums (Issue #2792 S1c-4a).
    Bei Gleichstand im Minimum gilt deterministisch die frueheste Stunde,
    unabhaengig von der Reihenfolge der Punkte (S1c-4b, Spec v1.5 Punkt 7);
    ``max_ts`` bleibt wie in ``hiking_field_min_max`` (AC-26)."""
    vals_ts = [(getattr(dp, field, None), dp.ts) for dp in points]
    vals_ts = [(float(v), ts) for v, ts in vals_ts if v is not None]
    if not vals_ts:
        return None
    min_val, min_ts = min(vals_ts, key=lambda x: (x[0], x[1]))
    max_val, max_ts = max(vals_ts, key=lambda x: x[0])
    return min_val, max_val, min_ts, max_ts


def _night_min_of_field(
    night_weather: Optional[NormalizedTimeseries],
    segments: Sequence[SegmentWeatherData],
    tz: ZoneInfo,
    field: str,
) -> Optional[float]:
    """Geteilter Kern (Issue #1410): Minimum EINES ForecastDataPoint-Feldes im
    Nachtfenster Ankunft -> 06:00 Folgetag.

    Fenster- und Datumsfilter sind fuer gemessene wie gefuehlte Temperatur
    identisch -- die beiden oeffentlichen Wrapper unterscheiden sich
    ausschliesslich im gelesenen Feld (``t2m_c`` bzw. ``wind_chill_c``).
    """
    if not night_weather or not night_weather.data or not segments:
        return None
    arrival_dt = display_end_time(segments[-1].segment)
    arrival_hour = local_hour(arrival_dt, tz)
    # Issue #1402: local_dt() statt rohem .astimezone(tz) -- s. Begruendung
    # oben in extract_day_window_hours().
    arrival_date = local_dt(arrival_dt, tz).date()
    next_day = arrival_date + timedelta(days=1)
    temps: list[float] = []
    for dp in night_weather.data:
        dp_local_dt = local_dt(dp.ts, tz)
        dp_date = dp_local_dt.date()
        is_same_day = dp_date == arrival_date
        is_next_day = dp_date == next_day
        in_range = (is_same_day and dp_local_dt.hour >= arrival_hour) or (
            is_next_day and dp_local_dt.hour <= 6
        )
        value = getattr(dp, field, None)
        if in_range and value is not None:
            temps.append(float(value))
    return min(temps) if temps else None


def night_temp_min_c(
    night_weather: Optional[NormalizedTimeseries],
    segments: Sequence[SegmentWeatherData],
    tz: ZoneInfo,
) -> Optional[float]:
    """Echte Nacht-Tiefsttemperatur am Schlafplatz (Issue #1319 Scheibe D).

    Fenster: Ankunft (Ende des letzten Segments) bis 06:00 Folgetag,
    gefiltert wie ``trip_report.py::_extract_night_rows`` Schritt 1 (gegen
    WeatherCacheService-"covers"-Kontamination durch Datenpunkte anderer
    Kalendertage), dann ``min(t2m_c)`` ueber die verbleibenden Punkte.
    ``None`` bei fehlenden Daten (fail-soft, kein Crash). Ersetzt NICHT
    ``_extract_night_rows()`` (bleibt fuer die grosse E-Mail-Tabelle
    unveraendert, DEC-3) -- separate, einfachere Ableitung ohne
    2h-Block-Aggregation.

    Signatur und Verhalten unveraendert (Issue #1410: nur der Rumpf wandert
    in den geteilten Kern ``_night_min_of_field``).
    """
    return _night_min_of_field(night_weather, segments, tz, "t2m_c")


def night_wind_chill_min_c(
    night_weather: Optional[NormalizedTimeseries],
    segments: Sequence[SegmentWeatherData],
    tz: ZoneInfo,
) -> Optional[float]:
    """Echte GEFUEHLTE Nacht-Tiefsttemperatur am Schlafplatz (Issue #1410).

    Exakt dasselbe Fenster und derselbe Datumsfilter wie
    ``night_temp_min_c()`` -- PO-Vorgabe „die gefuehlte Temperatur verhaelt
    sich exakt wie die gemessene" (F4). Einziger Unterschied: gelesen wird
    ``wind_chill_c`` statt ``t2m_c``.
    """
    return _night_min_of_field(night_weather, segments, tz, "wind_chill_c")
