"""TDD RED -- #3918: Trip-Ausblick westlich von UTC mischt fremde Ortstage ein.

Spec: docs/specs/fast/fix-3918-ausblick-utc-west.md (AC-1 bis AC-4)

Kern-Schicht, deterministisch, ohne Netz, kein Mock: echter Aufruf von
``trend_zeile`` (Zeilenbau des Zeitplaners) mit konstruierten
``SegmentWeatherData``. Die Zeitreihe hat die Form, die der Abruf im Betrieb
liefert: tageweise in UTC, bei UTC-7 also vom Ortsvortag 17 Uhr bis zum
Ortsfolgetag 16 Uhr (``_kappe_mitgezogenes_ende`` laesst den UTC-Tag des
Etappenendes ganz stehen). Das Etappenaggregat ist wie im Betrieb auf das
Segmentfenster begrenzt.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

DENVER = ZoneInfo("America/Denver")  # Januar: MST = UTC-7
WIEN = ZoneInfo("Europe/Vienna")  # Januar: MEZ = UTC+1
ETAPPENTAG = date(2027, 1, 15)
VORTAG = ETAPPENTAG - timedelta(days=1)
FOLGETAG = ETAPPENTAG + timedelta(days=1)


def _naiv_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _reihe(tz, von_utc: datetime, stunden: int, *, gewitter=None, regen=None):
    """Stuendliche Reihe ab ``von_utc`` (aware UTC); ``gewitter``/``regen``:
    {(Ortsdatum, Ortsstunde): Wert}, sonst kein Gewitter und trocken."""
    from app.models import ForecastDataPoint, ThunderLevel

    gewitter = gewitter or {}
    regen = regen or {}
    punkte = []
    for i in range(stunden):
        ts = von_utc + timedelta(hours=i)
        ort = ts.astimezone(tz)
        schluessel = (ort.date(), ort.hour)
        punkte.append(ForecastDataPoint(
            ts=ts, t2m_c=5.0 + (i % 7), wind10m_kmh=10.0 + (i % 5),
            gust_kmh=20.0 + (i % 9), precip_1h_mm=regen.get(schluessel, 0.0),
            thunder_level=gewitter.get(schluessel, ThunderLevel.NONE)))
    return punkte


def _etappe(tz, lat: float, lon: float, punkte: list, *, beginn: datetime,
            ankunft: datetime):
    """(Trip, Segment-Wetter) einer Etappe ``beginn``..``ankunft`` (Ortszeit, aware)."""
    from app.metric_catalog import build_default_display_config
    from app.models import (
        ForecastMeta, GPXPoint, NormalizedTimeseries, Provider, SegmentWeatherData,
        TripSegment,
    )
    from app.trip import Stage, Trip, Waypoint
    from services.weather_metrics import WeatherMetricsService

    meta = ForecastMeta(provider=Provider.OPENMETEO, model="fixture", grid_res_km=1.0)
    reihe = NormalizedTimeseries(meta=meta, data=punkte)
    lo, hi = _naiv_utc(beginn), _naiv_utc(ankunft)
    fenster = NormalizedTimeseries(meta=meta, data=[p for p in punkte if lo <= p.ts <= hi])
    punkt = GPXPoint(lat=lat, lon=lon, elevation_m=1600.0)
    seg = TripSegment(
        segment_id=1, start_point=punkt, end_point=punkt,
        start_time=beginn.astimezone(timezone.utc), end_time=ankunft.astimezone(timezone.utc),
        duration_hours=(ankunft - beginn).total_seconds() / 3600, distance_km=20.0,
        ascent_m=500.0, descent_m=500.0)
    swd = SegmentWeatherData(
        segment=seg, timeseries=reihe,
        aggregated=WeatherMetricsService().compute_basis_metrics(fenster, tz=tz),
        fetched_at=datetime(2027, 1, 14, 12, tzinfo=timezone.utc), provider="openmeteo")
    trip = Trip(id="t3918", name="Testtrip", display_config=build_default_display_config(),
                stages=[Stage(id="S1", name="Etappe 1", date=beginn.date(), waypoints=[
                    Waypoint(id="W1", name="P", lat=lat, lon=lon, elevation_m=1600)])])
    return trip, swd


def _zeile(tz, lat: float, lon: float, punkte: list, **etappe) -> dict:
    """Ausblickzeile ueber den echten ``trend_zeile``."""
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    trip, swd = _etappe(tz, lat, lon, punkte, **etappe)
    return trend_zeile(trip, aggregate_stage([swd]), [swd], "Fr", tz, report_type="evening")


def _gewitterzelle(zeile: dict) -> str:
    """Text der Gewitter-Zelle (Spalte ``thunder``) der Ausblickzeile."""
    from app.metric_catalog import build_default_display_config
    from output.renderers.compare_outlook_metric_ids import outlook_columns
    from output.renderers.email.helpers import outlook_auswahl
    from services.trip_report_scheduler import _ausblick_zeilen

    ids, formate = outlook_auswahl(
        _ausblick_zeilen(None, build_default_display_config(), "evening"))
    spalten = [c.get("metric_id") for c in outlook_columns(ids, formate)]
    assert "thunder" in spalten, f"Vorbedingung: Gewitterspalte im Ausblick: {spalten}"
    return zeile["cells"][spalten.index("thunder")]


# Denver: Etappe 08-20 Uhr Ortszeit (15-03 Uhr UTC), Abruf UTC 15.01. 00 Uhr bis
# 16.01. 23 Uhr = Ortsvortag 17 Uhr bis Ortsfolgetag 16 Uhr.
DEN_LAT, DEN_LON = 39.74, -104.99
DEN_BEGINN = datetime(2027, 1, 15, 8, tzinfo=DENVER)
DEN_ANKUNFT = datetime(2027, 1, 15, 20, tzinfo=DENVER)
DEN_ABRUF = datetime(2027, 1, 15, 0, tzinfo=timezone.utc)
DEN_STUNDEN = 48


def _denver(**werte) -> dict:
    return _zeile(DENVER, DEN_LAT, DEN_LON, _reihe(DENVER, DEN_ABRUF, DEN_STUNDEN, **werte),
                  beginn=DEN_BEGINN, ankunft=DEN_ANKUNFT)


def test_ac1_gewitter_am_ortsfolgetag_nicht_im_ausblick_des_etappentags():
    """AC-1: GIVEN eine Etappe in America/Denver (UTC-7), Ankunft 20 Uhr Ortszeit;
    die Zeitreihe hat am Ortsfolgetag 12 Uhr Gewitter HIGH, am Etappentag keines /
    WHEN ``trend_zeile`` die Ausblickzeile baut / THEN traegt ``hourly_thunder``
    keine Stunde mit Gewitterwert und die Gewitter-Zelle meldet kein Gewitter.
    RED heute: Folgetag 12 Uhr landet als Stunde 12 mit „hoch“ in der Zeile."""
    from app.models import ThunderLevel

    zeile = _denver(gewitter={(FOLGETAG, 12): ThunderLevel.HIGH})
    ohne = _denver()

    assert zeile["thunder"] == "NONE", "Vorbedingung: Etappenaggregat ohne Gewitter"
    gewitterstunden = [(h.hour, h.value) for h in zeile["hourly_thunder"] if h.value > 0]
    assert gewitterstunden == [], (
        f"hourly_thunder traegt Gewitter eines fremden Ortstags: {gewitterstunden}")
    assert _gewitterzelle(zeile) == _gewitterzelle(ohne), (
        f"Gewitter-Zelle meldet Gewitter des Folgetags: {_gewitterzelle(zeile)!r} "
        f"statt {_gewitterzelle(ohne)!r}")


def test_ac2_regen_am_ortsvortag_nicht_im_ausblick_des_etappentags():
    """AC-2: GIVEN dieselbe Etappe in UTC-7 mit 5 mm Regen am Ortsvortag 18 Uhr
    und trockenem Etappentag / WHEN ``trend_zeile`` die Ausblickzeile baut /
    THEN traegt ``hourly_precip`` um 18 Uhr keinen Wert groesser 0.
    RED heute: Vortag 18 Uhr landet als Stunde 18 mit 5 mm in der Zeile."""
    zeile = _denver(regen={(VORTAG, 18): 5.0})

    assert zeile["precip_mm"] == 0.0, "Vorbedingung: Etappenaggregat trocken"
    um_18 = [h.value for h in zeile["hourly_precip"] if h.hour == 18 and h.value > 0]
    assert um_18 == [], f"hourly_precip traegt Regen des Ortsvortags um 18 Uhr: {um_18}"


def test_ac4_gewitter_am_etappentag_bleibt_erhalten():
    """AC-4: GIVEN ein Gewitter am Etappentag selbst um 15 Uhr Ortszeit in UTC-7
    (dazu eines um 19 Uhr, das in UTC schon auf den Folgetag faellt) / WHEN
    ``trend_zeile`` die Ausblickzeile baut / THEN bleiben beide Stunden in
    ``hourly_thunder`` und die Gewitter-Zelle meldet das Gewitter."""
    from app.models import ThunderLevel
    from output.metric_format import thunder_label_value

    zeile = _denver(gewitter={(ETAPPENTAG, 15): ThunderLevel.HIGH,
                              (ETAPPENTAG, 19): ThunderLevel.MED})

    gewitterstunden = sorted((h.hour, h.value) for h in zeile["hourly_thunder"] if h.value > 0)
    assert gewitterstunden == [
        (15, float(thunder_label_value(ThunderLevel.HIGH))),
        (19, float(thunder_label_value(ThunderLevel.MED))),
    ], gewitterstunden
    assert _gewitterzelle(zeile) != _gewitterzelle(_denver()), (
        "Gewitter-Zelle meldet das Gewitter des Etappentags nicht")


def test_ac3_wien_zeile_wertgleich():
    """AC-3: GIVEN eine Etappe in Europe/Vienna (UTC+1), Abruf UTC-Tag 00-22 Uhr
    (Ortszeit 01-23 Uhr, Ende an Ortsmitternacht gekappt wie seit #3904) /
    WHEN ``trend_zeile`` die Ausblickzeile baut / THEN ist die Zeile wertgleich zum
    Zeilenbau aus der ungefilterten Reihe (Stand vor dem Fix)."""
    from app.models import ThunderLevel
    from output.renderers.email.outlook import build_outlook_row
    from services.trip_report_scheduler import (
        _ausblick_zeilen, ampel_mit_bezug, resolve_ampel,
    )
    from app.day_window import resolve_configured_window
    from services.weather_metrics import aggregate_stage

    lat, lon = 47.2, 11.4
    beginn = datetime(2027, 1, 15, 8, tzinfo=WIEN)
    ankunft = datetime(2027, 1, 15, 18, tzinfo=WIEN)
    punkte = _reihe(WIEN, datetime(2027, 1, 15, 0, tzinfo=timezone.utc), 23,
                    gewitter={(ETAPPENTAG, 14): ThunderLevel.MED},
                    regen={(ETAPPENTAG, 10): 2.0, (ETAPPENTAG, 22): 1.5})
    zeile = _zeile(WIEN, lat, lon, punkte, beginn=beginn, ankunft=ankunft)

    # Vorbedingung: die Reihe deckt die Ortsstunden 1..23 des Etappentags.
    assert [h.hour for h in zeile["hourly_wind"]] == list(range(1, 24))
    assert sorted((h.hour, h.value) for h in zeile["hourly_precip"] if h.value > 0) == [
        (10, 2.0), (22, 1.5)]
    assert [h.hour for h in zeile["hourly_thunder"] if h.value > 0] == [14]

    # Referenz: derselbe Zeilenbau wie heute in ``trend_zeile``, ungefiltert.
    trip, swd = _etappe(WIEN, lat, lon, punkte, beginn=beginn, ankunft=ankunft)
    rc = trip.report_config
    start_h, end_h = resolve_configured_window(
        getattr(rc, "day_window_start_hour", None), getattr(rc, "day_window_end_hour", None))
    referenz = build_outlook_row(
        aggregate_stage([swd]), list(punkte), "Fr", WIEN,
        ampel=ampel_mit_bezug(resolve_ampel(trip), None),
        outlook_rows=_ausblick_zeilen(rc, trip.display_config, "evening"),
        report_type="evening", context="route",
        day_window_start_hour=start_h, day_window_end_hour=end_h,
        segments=[swd], lang="de")

    assert zeile == referenz


# ---------------------------------------------------------------------------
# Adversary F001: Bezugstag ist der BEGINN des ERSTEN Segments
# ---------------------------------------------------------------------------

def _segment_wetter(tz, lat: float, lon: float, punkte: list, beginn: datetime,
                    ende: datetime, nr: int):
    from app.models import (
        ForecastMeta, GPXPoint, NormalizedTimeseries, Provider, SegmentWeatherData,
        TripSegment,
    )
    from services.weather_metrics import WeatherMetricsService

    meta = ForecastMeta(provider=Provider.OPENMETEO, model="fixture", grid_res_km=1.0)
    lo, hi = _naiv_utc(beginn), _naiv_utc(ende)
    punkt = GPXPoint(lat=lat, lon=lon, elevation_m=1600.0)
    seg = TripSegment(
        segment_id=nr, start_point=punkt, end_point=punkt,
        start_time=beginn.astimezone(timezone.utc), end_time=ende.astimezone(timezone.utc),
        duration_hours=(ende - beginn).total_seconds() / 3600, distance_km=10.0,
        ascent_m=200.0, descent_m=200.0)
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(meta=meta, data=list(punkte)),
        aggregated=WeatherMetricsService().compute_basis_metrics(
            NormalizedTimeseries(meta=meta, data=[p for p in punkte if lo <= p.ts <= hi]),
            tz=tz),
        fetched_at=datetime(2027, 1, 14, 12, tzinfo=timezone.utc), provider="openmeteo")


def test_f001_zwei_segmente_ueber_ortsmitternacht_bezug_ist_erster_beginn():
    """Adversary F001: GIVEN eine Etappe in Denver aus zwei Segmenten, das erste
    15:00-00:30 Uhr, das zweite 00:30-02:00 Uhr Ortszeit (beide Enden schon am
    Ortsfolgetag); Gewitter am Etappentag 15 Uhr und 5 mm Regen um 16 Uhr, ein
    Gewitter am Ortsfolgetag 12 Uhr / WHEN ``trend_zeile`` baut / THEN bleiben 15 Uhr
    und 16 Uhr erhalten und der Folgetag 12 Uhr verschwindet. Ein Bezug auf ein
    Segment-ENDE (erstes oder letztes) macht den Folgetag zum Bezug und wird rot."""
    from app.metric_catalog import build_default_display_config
    from app.models import ThunderLevel
    from app.trip import Stage, Trip, Waypoint
    from output.metric_format import thunder_label_value
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    punkte = _reihe(DENVER, DEN_ABRUF, DEN_STUNDEN,
                    gewitter={(ETAPPENTAG, 15): ThunderLevel.HIGH,
                              (FOLGETAG, 12): ThunderLevel.HIGH},
                    regen={(ETAPPENTAG, 16): 5.0})
    mitte = datetime(2027, 1, 16, 0, 30, tzinfo=DENVER)
    segmente = [
        _segment_wetter(DENVER, DEN_LAT, DEN_LON, punkte,
                        datetime(2027, 1, 15, 15, tzinfo=DENVER), mitte, 1),
        _segment_wetter(DENVER, DEN_LAT, DEN_LON, punkte,
                        mitte, datetime(2027, 1, 16, 2, tzinfo=DENVER), 2),
    ]
    trip = Trip(id="t3918", name="Testtrip", display_config=build_default_display_config(),
                stages=[Stage(id="S1", name="Etappe 1", date=ETAPPENTAG, waypoints=[
                    Waypoint(id="W1", name="P", lat=DEN_LAT, lon=DEN_LON, elevation_m=1600)])])
    zeile = trend_zeile(trip, aggregate_stage(segmente), segmente, "Fr", DENVER,
                        report_type="evening")

    gewitter = {(h.hour, h.value) for h in zeile["hourly_thunder"] if h.value > 0}
    assert gewitter == {(15, float(thunder_label_value(ThunderLevel.HIGH)))}, (
        f"Gewitterstunden nicht die des Etappentags: {sorted(gewitter)}")
    regen = {(h.hour, h.value) for h in zeile["hourly_precip"] if h.value > 0}
    assert regen == {(16, 5.0)}, f"Regen des Etappentags fehlt: {sorted(regen)}"


# ---------------------------------------------------------------------------
# Adversary F002: fail-soft ohne Segment-Startzeit
# ---------------------------------------------------------------------------

class _NurZeitreihe:
    """Segment-Wetter ohne ``.segment`` (Form der Test-Doubles im Bestand)."""

    def __init__(self, timeseries, aggregated):
        self.timeseries = timeseries
        self.aggregated = aggregated
        self.has_error = False


class _SegmentOhneStart:
    start_time = None


class _OhneStartzeit(_NurZeitreihe):
    """Segment-Wetter, dessen Segment keine Startzeit traegt."""

    segment = _SegmentOhneStart()


def _fail_soft_zeile(klasse) -> tuple[dict, list]:
    from app.models import ThunderLevel
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    punkte = _reihe(DENVER, DEN_ABRUF, DEN_STUNDEN,
                    gewitter={(FOLGETAG, 12): ThunderLevel.HIGH},
                    regen={(VORTAG, 18): 5.0})
    trip, echt = _etappe(DENVER, DEN_LAT, DEN_LON, punkte,
                         beginn=DEN_BEGINN, ankunft=DEN_ANKUNFT)
    double = klasse(echt.timeseries, echt.aggregated)
    zeile = trend_zeile(trip, aggregate_stage([echt]), [double], "Fr", DENVER,
                        report_type="evening")
    return zeile, punkte


def test_f002_ohne_segment_bleibt_reihe_ungefiltert():
    """Adversary F002: GIVEN Segment-Wetter ohne ``.segment`` / WHEN ``trend_zeile``
    baut / THEN kein Fehler und alle Stunden der Reihe bleiben (heutiges Verhalten)."""
    zeile, punkte = _fail_soft_zeile(_NurZeitreihe)

    assert len(zeile["hourly_wind"]) == len(punkte)
    assert [h.hour for h in zeile["hourly_thunder"] if h.value > 0] == [12]
    assert [h.hour for h in zeile["hourly_precip"] if h.value > 0] == [18]


def test_f002_segment_ohne_startzeit_bleibt_reihe_ungefiltert():
    """Adversary F002: GIVEN ein Segment mit ``start_time=None`` / WHEN der
    Etappentag-Filter laeuft / THEN kein Fehler und alle Punkte bleiben.
    Direkt am Filter: der nachgelagerte Gehzeit-Fenster-Bau
    (``segment_window_points``) setzt eine Startzeit voraus, sobald ``.segment``
    vorhanden ist -- das ist kein Teil dieses Fixes."""
    from services.trip_report_scheduler import _nur_etappentag

    punkte = _reihe(DENVER, DEN_ABRUF, DEN_STUNDEN)
    assert _nur_etappentag(punkte, [_OhneStartzeit(None, None)], DENVER) == punkte


def test_f002_leere_segmentliste_kein_fehler():
    """Adversary F002: GIVEN keine Segmente / WHEN der Etappentag-Filter laeuft /
    THEN bleibt die Punktliste unveraendert, kein Fehler. (``trend_zeile`` selbst
    ist ohne Segmente nicht aufrufbar: ``aggregate_stage([])`` wirft.)"""
    from services.trip_report_scheduler import _nur_etappentag

    punkte = _reihe(DENVER, DEN_ABRUF, 3)
    assert _nur_etappentag(punkte, [], DENVER) == punkte
