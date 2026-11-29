"""Kern-Schicht: der gemeinsame Berichtsaufbau des Trip-Briefings reicht
Provider, Trend, Nachtreihe und Ausblick-Zustand wirklich durch (#3148).

Spec: docs/specs/modules/trip_briefing_aufbau.md (Baustein aus #3128)

Adversary-Funde F007/F008/F009/F011 aus #3128: Verfaelschungen der
Durchreichung in ``services.trip_briefing_aufbau`` bzw. im Versand-Render
(``NotificationService.send_trip_report``) fing kein Test.

Kein Mock der eigenen Annahme: echte Funktionen werden durch aufzeichnende
Huellen ersetzt, die danach das Original aufrufen (Demo-Modus mit
``FixtureProvider``, netzfrei). Einzige Stellvertreter sind netzabhaengige
Zweige (Trend-Abruf), deren Ergebnis als echtes ``TrendResult`` vorgegeben
wird. Der Versand laeuft ueber ``KanalRig`` (Drahtende auf 127.0.0.1).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import pytest

from app.models import OutlookState, TrendResult
from output.renderers.trip_report import TripReportFormatter
from services import segment_weather as sw
from services import trip_briefing_aufbau as aufbau
from services.trip_report_scheduler import TripReportSchedulerService as Sched
from tests.test_preview_trend_laeuft_nebenlaeufig import _bau, _trip

#: Bewusst NICHT der Fail-soft-Horizont (OPENMETEO_MAX_FORECAST_DAYS): kommt
#: die Zahl nicht an, faellt der Text auf jenen zurueck und der Test wird rot.
_HORIZONT = 9
_HINWEIS = f"max. {_HORIZONT} Tage"


@pytest.fixture
def nacht_immer(monkeypatch):
    monkeypatch.setattr(sw, "night_weather_needed", lambda dc: True)


def test_demo_vorschau_reicht_provider_an_haupt_und_nachtabruf(monkeypatch, nacht_immer):
    """F007: Haupt- UND Nachtabruf der Demo-Vorschau bekommen den Fixture-Provider
    (sonst Live-Abruf in der Demo)."""
    angekommen: dict[str, object] = {}
    orig_fetch, orig_night = Sched._fetch_weather, sw.fetch_night_weather

    def fetch(self, segments, provider=None):
        angekommen["haupt"] = provider
        return orig_fetch(self, segments, provider=provider)

    def night(seg, *a, provider=None, **kw):
        angekommen["nacht"] = provider
        if provider is None:  # kein Live-Abruf im Test, Befund steht schon fest
            return None
        return orig_night(seg, *a, provider=provider, **kw)

    monkeypatch.setattr(Sched, "_fetch_weather", fetch)
    monkeypatch.setattr(sw, "fetch_night_weather", night)
    trip, heute = _trip()
    _bau(trip, heute)

    from providers.fixture import FixtureProvider
    assert isinstance(angekommen.get("haupt"), FixtureProvider), angekommen
    assert isinstance(angekommen.get("nacht"), FixtureProvider), (
        f"Nachtabruf der Demo-Vorschau ohne Fixture-Provider: {angekommen}")
    assert angekommen["nacht"] is angekommen["haupt"]


def test_gewitter_vorschau_erhaelt_trendzeilen_und_nachtreihe(monkeypatch):
    """F008: die Gewitter-Vorschau bekommt Trend-Zeilen und Nachtreihe und leitet
    das Gewitter der Folgeetappe aus dem Trend ab."""
    from tests.tdd.test_preview_thunder_matches_sent import _TARGET, build_thunder_scenario

    trip, seg_weather, trend, _tf, render_options, _name, tz = build_thunder_scenario()
    nacht = seg_weather[-1].timeseries
    angekommen: dict[str, object] = {}
    orig = Sched._build_thunder_forecast_from_trend_or_fetch

    def gewitter(self, *a, **kw):
        angekommen.update(kw)
        if kw.get("multi_day_trend") is None:  # Fallback waere ein Live-Abruf
            return None
        return orig(self, *a, **kw)

    monkeypatch.setattr(Sched, "_build_thunder_forecast_from_trend_or_fetch", gewitter)
    anr = aufbau.trip_anreicherung_bauen(
        Sched(user_id="nutzer-3148"), trip, _TARGET, seg_weather,
        report_type="evening", now_utc=datetime(2026, 7, 15, 5, tzinfo=timezone.utc),
        trip_tz=tz, render_options=render_options, night_weather=nacht,
        trend_result=TrendResult(rows=trend, state=OutlookState.FOUND),
    )
    assert angekommen.get("multi_day_trend") is trend, "Trend-Zeilen kamen nicht an"
    assert angekommen.get("night_weather") is nacht, "Nachtreihe kam nicht an"
    assert anr.thunder_forecast and anr.thunder_forecast.get("+1"), anr.thunder_forecast


def test_vorschau_nennt_horizont_und_reicht_report_config_an_formatter(monkeypatch, nacht_immer):
    """F009 (Vorschau): ``Ausblick entfaellt`` nennt den echten Horizont; der
    Formatter bekommt die report_config des Trips."""
    beim_formatter: dict[str, object] = {}
    orig_format = TripReportFormatter.format_email

    def format_email(self, *a, **kw):
        beim_formatter.update(kw)
        return orig_format(self, *a, **kw)

    monkeypatch.setattr(TripReportFormatter, "format_email", format_email)
    monkeypatch.setattr(Sched, "_build_stage_trend", lambda self, *a, **kw: TrendResult(
        rows=None, state=OutlookState.BEYOND_HORIZON, horizon_days=_HORIZONT))
    trip, heute = _trip()
    report, *_ = _bau(trip, heute)

    assert _HINWEIS in report.email_plain, "Vorschau nennt den Horizont nicht"
    assert beim_formatter.get("outlook_horizon_days") == _HORIZONT
    assert beim_formatter.get("report_config") is trip.report_config


def test_vorschau_meldet_verworfenen_trend_als_warnung(monkeypatch, caplog, nacht_immer):
    """F011: scheitern Hauptabruf UND Trend, steht der verworfene Trend im WARNING-Log."""
    def abruf_kaputt(self, segments, provider=None):
        raise RuntimeError("abruf kaputt 3148")

    def trend_kaputt(self, *a, **kw):
        raise ValueError("trend kaputt 3148")

    monkeypatch.setattr(Sched, "_fetch_weather", abruf_kaputt)
    monkeypatch.setattr(Sched, "_build_stage_trend", trend_kaputt)
    caplog.set_level(logging.WARNING, logger=aufbau.logger.name)
    trip, heute = _trip()
    with pytest.raises(RuntimeError, match="abruf kaputt 3148"):
        _bau(trip, heute)
    treffer = [r for r in caplog.records if "Vorschau-Trend verworfen" in r.getMessage()]
    assert treffer and treffer[0].levelno == logging.WARNING, caplog.text
    assert "trend kaputt 3148" in treffer[0].getMessage()


@pytest.fixture
def rig(monkeypatch):
    from tests.helpers.versand_fixture import rig_starten
    r = rig_starten(monkeypatch)
    yield r
    r.stoppen()


def test_versand_mail_nennt_horizont_wenn_ausblick_entfaellt(rig):
    """F009 (Versand): Zustand und Horizont des Ausblicks erreichen die zugestellte Mail."""
    from tests.helpers.versand_fixture import anfrage, dienst, letzte_mail, nutzer_anlegen

    uid = "nutzer-3148"
    nutzer_anlegen(uid, "de")
    dienst(rig, uid).send_trip_report(anfrage(
        uid, outlook_state=OutlookState.BEYOND_HORIZON, outlook_horizon_days=_HORIZONT))
    assert _HINWEIS in letzte_mail(rig)["plain"], "Versand-Mail nennt den Horizont nicht"


def test_versand_rendert_mit_nachgeruestetem_trip(monkeypatch):
    """F012 (Adversary F-A): der Versand tauscht nach dem Segmentbau auf den
    nachvermessenen Trip; beim Render (``send_trip_report``) kommt die heutige
    Etappe mit Kilometrierung an, nicht der unvermessene Bestand."""
    from services.notification_service import NotificationService
    from tests.helpers.ortstag import utc_tag
    from tests.tdd.test_ausblick_schleife_bewahrt_alle_nachgeruesteten_kilometrierungen import (
        _settings_no_transport, _trip_mit_n_unvermessenen_etappen, _uid,
    )
    from app.models import TripReportConfig

    beim_render: list = []
    orig_send = NotificationService.send_trip_report

    def send(self, request, *a, **kw):
        beim_render.append(request)
        return orig_send(self, request, *a, **kw)

    monkeypatch.setattr(NotificationService, "send_trip_report", send)
    heute = utc_tag()
    uid = _uid("3148")
    trip = _trip_mit_n_unvermessenen_etappen(uid, [heute])
    trip.report_config = TripReportConfig(
        trip_id=trip.id, send_email=False, send_telegram=False, send_sms=False)
    trip.alert_cooldown_minutes = 0
    Sched(_settings_no_transport(), user_id=uid)._send_trip_report_outcome(
        trip, "evening", target_date=heute)

    assert beim_render, "Testaufbau: Versand erreichte den Render nicht"
    etappe = beim_render[-1].trip.get_stage_for_date(heute)
    km = [wp.distance_from_start_km for wp in etappe.waypoints]
    assert all(k is not None for k in km), f"Render bekam unvermessenen Trip: {km}"
