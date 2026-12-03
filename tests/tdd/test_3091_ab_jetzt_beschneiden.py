"""#3091 F001: Grenze und Vergleich von ``_ab_jetzt_beschneiden`` (Heute-Abruf,
#2417 AC-31). Echte Datenobjekte, keine Mocks."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import (
    ForecastDataPoint, ForecastMeta, GPXPoint, NormalizedTimeseries, Provider,
    SegmentWeatherData, SegmentWeatherSummary, TripSegment,
)
from services.trip_report_scheduler import TripReportSchedulerService

TAG = datetime(2026, 9, 25, tzinfo=timezone.utc)


def _segment(start: datetime, stunden: list[int]) -> SegmentWeatherData:
    p = GPXPoint(lat=47.0, lon=11.0)
    seg = TripSegment(segment_id=1, start_point=p, end_point=p, start_time=start,
                      end_time=start + timedelta(hours=2), duration_hours=2.0,
                      distance_km=1.0, ascent_m=0, descent_m=0)
    meta = ForecastMeta(provider=Provider.MOSMIX, model="m", grid_res_km=1.0)
    ts = NormalizedTimeseries(meta=meta, data=[
        ForecastDataPoint(ts=TAG + timedelta(hours=h), t2m_c=float(h)) for h in stunden])
    return SegmentWeatherData(segment=seg, timeseries=ts, aggregated=SegmentWeatherSummary(),
                              fetched_at=TAG, provider="x")


def test_punkte_ab_aktueller_stunde_bleiben_vorherige_fallen():
    """Given jetzt 10:45 und Punkte 08-12 / Then bleibt 10:00 (laufende Stunde),
    09:00 und 08:00 fallen; die Quell-Zeitreihe (Cache) bleibt unveraendert."""
    jetzt = TAG + timedelta(hours=10, minutes=45)
    sw = _segment(jetzt, [8, 9, 10, 11, 12])
    ergebnis = TripReportSchedulerService._ab_jetzt_beschneiden([sw], jetzt)
    assert [dp.ts.hour for dp in ergebnis[0].timeseries.data] == [10, 11, 12]
    assert len(sw.timeseries.data) == 5


def test_volle_stunde_jetzt_behaelt_den_punkt_dieser_stunde():
    """Given jetzt genau 10:00 / Then bleibt der 10:00-Punkt (>=, nicht >)."""
    jetzt = TAG + timedelta(hours=10)
    ergebnis = TripReportSchedulerService._ab_jetzt_beschneiden(
        [_segment(jetzt, [9, 10, 11])], jetzt)
    assert [dp.ts.hour for dp in ergebnis[0].timeseries.data] == [10, 11]


def test_ungeklemmter_teil_bleibt_unveraendert():
    """Segment, dessen Start nicht ``jetzt`` ist (kein geklemmter Teil)."""
    jetzt = TAG + timedelta(hours=10, minutes=45)
    sw = _segment(TAG + timedelta(hours=13), [8, 9, 13])
    ergebnis = TripReportSchedulerService._ab_jetzt_beschneiden([sw], jetzt)
    assert ergebnis[0] is sw
