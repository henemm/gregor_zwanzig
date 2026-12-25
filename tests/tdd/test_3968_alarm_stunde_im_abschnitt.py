"""TDD RED -- der Alarm nennt als staerkste Stunde nur eine Stunde im Abschnitt (#3968).

SPEC: docs/specs/fast/fix-3968-alarm-stunde-im-abschnitt.md (AC-1 bis AC-3, T-1 bis T-4)

Bug aus Nutzersicht (Staging-Abnahme #3953): die Alarm-Mail nannte 01:00 Uhr als
staerkste Stunde, obwohl die Abschnitte nachmittags lagen. Wert und Uhrzeit kamen aus
verschiedenen Fenstern: der Wert aus dem Abschnitt, die Uhrzeit aus der ganzen
Tagesreihe.

Gemessen an der Wirkstelle: der echte Einstieg ``TripAlertService
.check_and_send_alerts`` (Ereigniszeit im Alarm-Protokoll, aus der alle vier Kanaele
ihre Uhrzeit beziehen) sowie beide Aufrufer der Ereigniszeit in der geteilten Engine
(``ampel_alarm.ampel_changes`` und ``DeviationAlertEngine._detect_all_changes``) mit
Punkten, wie ``TripSegmentWeatherAdapter.to_points`` sie baut (Trip-Abschnitt bzw.
Tagesfenster des Orts-Vergleichs). Kein ``Mock()``/``patch()``/``MagicMock``, kein
Netz; jede Kennung ist ein frischer Nutzer.

Wetterlage: Tagesreihe 00:00 bis 23:00 Uhr UTC. Im Abschnitt (12:00 bis 16:00 Uhr UTC)
sind die Boeen um 14:00 Uhr am staerksten (50 km/h, Orange in der Vorlage
„allgemein"); nachts um 01:00 Uhr UTC, ausserhalb des Abschnitts, liegen sie hoeher
(90 km/h).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from app.models import (
    ForecastDataPoint, ForecastMeta, GPXPoint, NormalizedTimeseries, Provider,
    SegmentWeatherData, SegmentWeatherSummary, TripSegment,
)

from tests.helpers.alert_log_fixtures import LAT, LON, settings_email_only
from tests.helpers.kanal_fake_transporte import kanal_auswahl
from tests.tdd.test_3944_alarm_hoehengrenzen import _eintraege, _profil, _trip, _uid

JETZT = "2026-07-20T12:30:00+00:00"
TAG_BEGINN = datetime(2026, 7, 20, 0, tzinfo=timezone.utc)
ABSCHNITT_BEGINN = datetime(2026, 7, 20, 12, tzinfo=timezone.utc)
ABSCHNITT_ENDE = datetime(2026, 7, 20, 16, tzinfo=timezone.utc)
SPITZE_IM_ABSCHNITT = datetime(2026, 7, 20, 14, tzinfo=timezone.utc)
NACHT_SPITZE = datetime(2026, 7, 20, 1, tzinfo=timezone.utc)
BOE = "gust_max_kmh"


# ───────────────────────────── Wetter ────────────────────────────────────────

def _reihe(ruhig: float, *, abschnitt: dict[int, float] | None = None,
           nacht: float | None = None) -> NormalizedTimeseries:
    """Ganze Tagesreihe (24 Stunden UTC). ``abschnitt`` = {Stunde: Boe} im Abschnitt,
    ``nacht`` = Boe um 01:00 Uhr UTC, ausserhalb des Abschnitts."""
    werte = {h: ruhig for h in range(24)} | (abschnitt or {})
    if nacht is not None:
        werte[NACHT_SPITZE.hour] = nacht
    punkte = [ForecastDataPoint(ts=TAG_BEGINN + timedelta(hours=h), t2m_c=15.0,
                                wind10m_kmh=5.0, gust_kmh=werte[h], precip_1h_mm=0.0)
              for h in range(24)]
    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0),
        data=punkte)


def _abschnitt(kennung, boe_aggregat: float, reihe: NormalizedTimeseries) -> SegmentWeatherData:
    """Abschnitt 12:00 bis 16:00 Uhr UTC; das Aggregat ist der Abschnittswert (wie die
    echte Aggregation ueber die Stunden im Abschnitt), die Reihe traegt den ganzen Tag."""
    segment = TripSegment(
        segment_id=kennung,
        start_point=GPXPoint(lat=LAT, lon=LON, elevation_m=1000, distance_from_start_km=0.0),
        end_point=GPXPoint(lat=LAT + 0.05, lon=LON, elevation_m=1400, distance_from_start_km=5.0),
        start_time=ABSCHNITT_BEGINN, end_time=ABSCHNITT_ENDE,
        duration_hours=4.0, distance_km=5.0, ascent_m=400, descent_m=0,
    )
    return SegmentWeatherData(
        segment=segment, timeseries=reihe,
        aggregated=SegmentWeatherSummary(gust_max_kmh=boe_aggregat),
        fetched_at=datetime(2026, 7, 20, 12, tzinfo=timezone.utc), provider="openmeteo",
    )


def _ruhig(kennung=1) -> SegmentWeatherData:
    return _abschnitt(kennung, 20.0, _reihe(20.0))


def _sturm(kennung=1) -> SegmentWeatherData:
    """Abschnittswert 50 km/h um 14:00 Uhr, nachts 90 km/h ausserhalb."""
    return _abschnitt(kennung, 50.0,
                      _reihe(20.0, abschnitt={13: 40.0, SPITZE_IM_ABSCHNITT.hour: 50.0},
                             nacht=90.0))


def _ampel() -> dict:
    """Echte aufgeloeste Ampel, Vorlage „allgemein": Boeen 30/45/60, Alarm ab Orange."""
    from app.ampel import resolve_ampel

    return resolve_ampel({"ampel": {"template": "allgemein"}})


def _config(ampel: dict):
    from services.point_weather import AlertEvaluationConfig

    # Wie der Orts-Vergleich ohne Wetter-Reiter (#1971): jedes Ampel-Feld ist aktiv.
    return AlertEvaluationConfig(
        channels={"email"}, display_config=None, supplement_missing_levels=True, ampel=ampel)


def _punkte(wetter: SegmentWeatherData):
    """Punkt, wie ``TripSegmentWeatherAdapter.to_points`` ihn baut (mit ``fenster``)."""
    from services.point_weather import TripSegmentWeatherAdapter

    punkt, = TripSegmentWeatherAdapter.to_points([wetter])
    assert punkt.fenster == (ABSCHNITT_BEGINN, ABSCHNITT_ENDE), punkt.fenster
    return [punkt]


def _ohne_fenster(wetter: SegmentWeatherData):
    punkte = _punkte(wetter)
    punkte[0].fenster = None
    return punkte


def _im_abschnitt(zeit) -> bool:
    return zeit is not None and ABSCHNITT_BEGINN <= zeit <= ABSCHNITT_ENDE


# ═══════════ T-1 (AC-1) — Trip: Ereigniszeit im Alarm-Protokoll ══════════════

def test_t1_trip_alarm_nennt_die_stunde_des_abschnittswerts_nicht_die_nacht():
    """AC-1 GIVEN Tagesreihe mit hoeherer Boe nachts ausserhalb, Abschnitt nachmittags
    mit 50 km/h um 14:00 Uhr / WHEN der Trip-Alarm laeuft / THEN ist die Ereigniszeit
    im Protokoll 14:00 Uhr UTC, nicht 01:00 Uhr."""
    from services.trip_alert import TripAlertService

    uid = _uid("3968t1")
    mails: list[str] = []
    with freeze_time(JETZT, tick=True):
        trip = _trip("t-3968-t1", template="allgemein", metrics=("gust",))
        trip.alert_channels = kanal_auswahl("email")
        _profil(uid)
        TripAlertService(
            settings=settings_email_only(), user_id=uid, throttle_hours=0,
            mail_sink=lambda subject, body, **_kw: mails.append(body),
        ).check_and_send_alerts(trip, [_ruhig()], fresh_weather=[_sturm()])
    assert len(mails) == 1 and "Böen" in mails[0], mails
    eintrag, = _eintraege(uid)
    assert eintrag.get("event_at"), eintrag
    zeit = datetime.fromisoformat(eintrag["event_at"])
    assert zeit != NACHT_SPITZE, f"Ereigniszeit ist die Nachtstunde ausserhalb: {zeit}"
    assert zeit == SPITZE_IM_ABSCHNITT, eintrag


# ═══════════ T-2 (AC-3) — Orts-Vergleich: ampel_changes ═══════════════════════

def test_t2_orts_vergleich_ampel_ereignis_liegt_im_tagesfenster():
    """AC-3 GIVEN Orts-Punkt mit Tagesfenster, hoehere Nachtstunde ausserhalb, Anker
    ohne Fenster (Orts-Anker) / WHEN ``ampel_changes`` laeuft / THEN liegt
    ``occurred_at`` im Tagesfenster, bei der Stunde des Fensterwerts."""
    from services.ampel_alarm import ampel_changes

    ampel = _ampel()
    ch, = ampel_changes(_ohne_fenster(_ruhig()), _punkte(_sturm()), _config(ampel), {}, ampel)
    assert (ch.metric, ch.new_value, ch.stufe_bis) == (BOE, 50.0, "orange"), ch
    assert _im_abschnitt(ch.occurred_at), f"occurred_at ausserhalb des Fensters: {ch.occurred_at}"
    assert ch.occurred_at == SPITZE_IM_ABSCHNITT


# ═══════════ T-3 (AC-3) — zweiter Aufrufer: _detect_all_changes ═══════════════

def test_t3_detect_all_changes_ereignis_liegt_im_fenster():
    """AC-3 GIVEN Punkt mit ``fenster``, hoehere Nachtstunde ausserhalb / WHEN
    ``DeviationAlertEngine._detect_all_changes`` laeuft / THEN liegt ``occurred_at``
    im Fenster, bei der Stunde des Fensterwerts."""
    from services.deviation_alert_engine import DeviationAlertEngine
    from services.weather_change_detection import WeatherChangeDetectionService

    detector = WeatherChangeDetectionService(thresholds={BOE: 10.0})
    ch, = DeviationAlertEngine._detect_all_changes(
        detector, _punkte(_ruhig()), _punkte(_sturm()))
    assert (ch.metric, ch.new_value) == (BOE, 50.0), ch
    assert _im_abschnitt(ch.occurred_at), f"occurred_at ausserhalb des Fensters: {ch.occurred_at}"
    assert ch.occurred_at == SPITZE_IM_ABSCHNITT


# ═══════════ T-4 (AC-2) — ohne Fenster unveraendert ══════════════════════════

@pytest.mark.parametrize("aufrufer", ["ampel_changes", "_detect_all_changes"])
def test_t4_ohne_fenster_bleibt_die_spitze_der_ganzen_reihe(aufrufer):
    """AC-2 GIVEN Punkt ohne ``fenster`` (Orts-Anker, alte Punkte) / WHEN die
    Ereigniszeit bestimmt wird / THEN ist sie wie bisher die Spitze der ganzen Reihe."""
    from services.ampel_alarm import ampel_changes
    from services.deviation_alert_engine import DeviationAlertEngine
    from services.weather_change_detection import WeatherChangeDetectionService

    alt, neu = _ohne_fenster(_ruhig()), _ohne_fenster(_sturm())
    if aufrufer == "ampel_changes":
        ampel = _ampel()
        ch, = ampel_changes(alt, neu, _config(ampel), {}, ampel)
    else:
        ch, = DeviationAlertEngine._detect_all_changes(
            WeatherChangeDetectionService(thresholds={BOE: 10.0}), alt, neu)
    assert ch.occurred_at == NACHT_SPITZE, ch.occurred_at
