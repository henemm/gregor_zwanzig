"""TDD — Issue #2015 (C5-14): Alarm-Basis faellt nicht STILL auf UTC.

``SegmentWeatherService`` rechnet die Basis-Metriken (Tagesfenster,
Beginn-Stunde) in der Zone des Segment-Startpunkts. Bis #2015 kam die Zone
aus ``location_tz()``, das bei einem nicht aufloesbaren Punkt wortlos UTC
liefert — in diesem Rechenpfad gibt es kein ``local_stamp()``, das den
Rueckfall sichtbar machen koennte. Jetzt geht der Pfad ueber
``first_resolvable_tz(..., context_label="segment_weather")``, das den
Rueckfall entprellt protokolliert.

Netzfrei: echter Fake-Provider (kein Mock), echter
``SegmentWeatherService.fetch_segment_weather``-Pfad, Beobachtung ueber das
Protokoll (``caplog``).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import pytest

from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    TripSegment,
)
from services.segment_weather import SegmentWeatherService
from services.weather_cache import reset_shared_weather_cache_for_tests
import utils.timezone as tzmod

WARN_TEXT = "Keine aufloesbare Zeitzone fuer segment_weather"

# Alpen: Europe/Vienna, eindeutig aufloesbar.
ALPEN = (47.05, 11.55)


class _FinderOhneTreffer:
    """Stand-in fuer TimezoneFinder, der fuer keinen Punkt eine Zone kennt —
    der Produktfall "Zone nicht bestimmbar" (Finder liefert ``None``). Ueber
    die vorhandene Singleton-Naht ``_tf_instance`` eingesetzt (Muster der
    Uhr-Naht ``_utc_today`` in ``test_zonen_warnung_entprellt.py``); der
    Aufloeser selbst laeuft unveraendert."""

    def timezone_at(self, *, lat: float, lng: float):
        return None


@pytest.fixture(autouse=True)
def _reset():
    reset_shared_weather_cache_for_tests()
    tzmod.reset_zonen_warnung()
    yield
    reset_shared_weather_cache_for_tests()
    tzmod.reset_zonen_warnung()


class _FlatProvider:
    """Fake-Provider (KEIN Mock): 24 h ruhige Stundenwerte ab ``anchor``."""

    def __init__(self, anchor: datetime) -> None:
        self._anchor = anchor

    @property
    def name(self) -> str:
        return "openmeteo"

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble: bool = True, enrich_snow: bool = True):
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2",
                            grid_res_km=2.2, run=self._anchor, interp="grid_point")
        data = [ForecastDataPoint(ts=self._anchor + timedelta(hours=h), t2m_c=12.0)
                for h in range(24)]
        return NormalizedTimeseries(meta=meta, data=data)


def _fetch(lat: float, lon: float) -> None:
    anchor = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = anchor + timedelta(hours=2)
    segment = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=lat, lon=lon, elevation_m=1000),
        end_point=GPXPoint(lat=lat, lon=lon, elevation_m=1200),
        start_time=start, end_time=start + timedelta(hours=2),
        duration_hours=2.0, distance_km=4.0, ascent_m=200.0, descent_m=0.0,
    )
    result = SegmentWeatherService(_FlatProvider(anchor)).fetch_segment_weather(
        segment, enrich_ensemble=False, enrich_snow=False, priority="user_briefing",
    )
    assert not result.has_error, f"Abruf fehlgeschlagen: {result.error_message}"


def test_segment_ohne_aufloesbare_zone_protokolliert_den_utc_rueckfall(caplog, monkeypatch):
    """GIVEN ein Segment, dessen Startpunkt keine aufloesbare Zone hat
    WHEN die Segment-Wetterdaten (Alarm-/Briefing-Basis) berechnet werden
    THEN steht der UTC-Rueckfall mit dem Label ``segment_weather`` im
    Protokoll — er passiert nicht mehr still."""
    monkeypatch.setattr(tzmod, "_tf_instance", _FinderOhneTreffer())
    assert tzmod.resolve_location_tz(GPXPoint(*ALPEN)) is None, "Vorbedingung"
    with caplog.at_level(logging.WARNING, logger="utils.timezone"):
        _fetch(*ALPEN)
    treffer = [r for r in caplog.records if WARN_TEXT in r.getMessage()]
    assert treffer, (
        "Kein Protokolleintrag fuer den UTC-Rueckfall der Segment-Zone — die "
        "Alarm-Basis rechnet still in Weltzeit (Issue #2015, C5-14). "
        f"Protokoll: {[r.getMessage() for r in caplog.records]}"
    )


def test_segment_mit_aufloesbarer_zone_protokolliert_nichts(caplog):
    """Gegenprobe: mit aufloesbarer Zone (Alpen) gibt es KEINE Warnung —
    sonst waere auch ein Pfad gruen, der pauschal immer warnt."""
    with caplog.at_level(logging.WARNING, logger="utils.timezone"):
        _fetch(*ALPEN)
    treffer = [r for r in caplog.records if WARN_TEXT in r.getMessage()]
    assert not treffer, f"Unerwartete Rueckfall-Warnung: {[r.getMessage() for r in treffer]}"
