"""Alarm-Metrik-Auflösung: richtungsbewusste Katalog-Primitive und fail-soft
Alarm-Renderer (Issue #2408).

SPEC: docs/specs/modules/alert_metric_resolution.md (AC-1 .. AC-7, AC-9)

Kern-Schicht: deterministisch, kein Netz, keine Mocks. Unbekannte Felder
entstehen direkt als `WeatherChange(metric="gibt_es_nicht")` (Katalog-Drift),
Katalog-Varianten über den `_registry`-Seam. Versand geht über den echten
`NotificationService` mit `mail_sink` (Mail landet in einer Liste statt SMTP).

RED-Gründe vor der Implementierung:
- `metric_id_for_field_direction` fehlt im Katalog -> ImportError (AC-1, AC-9).
- `to_alert_message` / `to_multi_point_alert_message` brechen bei einem
  unbekannten Feld mit `KeyError` ab (AC-2, AC-3).
- `send_deviation_alert` / `send_multi_location_deviation_alert` brechen
  ebenso ab, statt die amtliche Warnung zuzustellen bzw. still nichts zu
  senden (AC-4, AC-5, AC-6).
"""
from __future__ import annotations

import dataclasses
import logging
import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.ampel import resolve_ampel
from app.config import Settings
from app.metric_catalog import get_metric, metric_and_aggregation_for_field
from app.models import (
    ChangeSeverity,
    GPXPoint,
    SegmentWeatherData,
    SegmentWeatherSummary,
    TripSegment,
    WeatherChange,
)
from app.trip import Stage, Trip, Waypoint
from output.renderers.alert.project import (
    _metric_id_of,
    _resolve_metric_id,
    to_alert_message,
    to_multi_point_alert_message,
)
from output.renderers.alert.render import (
    render_email,
    render_sms,
    render_subject,
    render_telegram,
)
from services.notification_service import NotificationService
from services.official_alerts import OfficialAlert
from services.point_weather import PointWeatherData

UTC = timezone.utc
TRIP_TZ = ZoneInfo("Europe/Vienna")
NOW = datetime(2026, 7, 1, 7, 30, tzinfo=UTC)
LAT, LON = 46.6, 12.9


# ── Fixturen ───────────────────────────────────────────────────────────────


def _segment_weather(**summary) -> SegmentWeatherData:
    seg = TripSegment(
        segment_id="1",
        start_point=GPXPoint(lat=LAT, lon=LON, elevation_m=1900.0, distance_from_start_km=0.0),
        end_point=GPXPoint(lat=LAT + 0.1, lon=LON + 0.1, elevation_m=2100.0,
                           distance_from_start_km=6.0),
        start_time=datetime(2026, 7, 1, 6, 0, tzinfo=UTC),
        end_time=datetime(2026, 7, 1, 9, 0, tzinfo=UTC),
        duration_hours=3.0, distance_km=6.0, ascent_m=200.0, descent_m=0.0,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=None,
        aggregated=SegmentWeatherSummary(**summary),
        fetched_at=NOW, provider="openmeteo",
    )


def _known_change() -> WeatherChange:
    return WeatherChange(
        metric="wind_max_kmh", old_value=30.0, new_value=60.0, delta=30.0,
        threshold=15.0, severity=ChangeSeverity.MAJOR, direction="increase",
        segment_id="1", occurred_at=datetime(2026, 7, 1, 8, 0, tzinfo=UTC),
    )


def _unknown_change() -> WeatherChange:
    """Δ-Ereignis auf einem Feld ohne Katalog-Eintrag (Katalog-Drift)."""
    return WeatherChange(
        metric="gibt_es_nicht", old_value=1.0, new_value=9.0, delta=8.0,
        threshold=2.0, severity=ChangeSeverity.MAJOR, direction="increase",
        segment_id="1", occurred_at=datetime(2026, 7, 1, 8, 0, tzinfo=UTC),
    )


def _trip_msg(changes):
    return to_alert_message(
        changes, [_segment_weather(wind_max_kmh=60.0)], "Testtrip",
        tz=TRIP_TZ, stand_at="10:00", now_utc=NOW, ampel=resolve_ampel(None),
    )


def _point(name: str) -> PointWeatherData:
    return PointWeatherData(
        id=name.lower(), name=name, lat=43.12, lon=6.13, timeseries=None,
        aggregated=SegmentWeatherSummary(wind_max_kmh=60.0), fetched_at=NOW,
        provider="openmeteo",
    )


def _multi_msg(groups):
    return to_multi_point_alert_message(
        groups, tz=ZoneInfo("Europe/Paris"), stand_at="10:00", ampel=resolve_ampel(None),
    )


def _texte(msg) -> dict[str, str]:
    """Gerenderte Texte aller Kanäle (Premium-SMS nutzt den SMS-Renderer)."""
    subject = render_subject(msg)
    html, plain = render_email(msg)
    return {
        "subject": subject, "email_html": html, "email_plain": plain,
        "telegram": render_telegram(msg), "sms": render_sms(msg),
        "premium_sms": render_sms(msg, limit=160),
    }


def _settings() -> Settings:
    return Settings(
        smtp_host="smtp.test.invalid", smtp_user="t@test.invalid",
        smtp_pass="x", mail_to="to@test.invalid",
    )


def _user() -> str:
    return f"tdd-2408-{uuid.uuid4().hex[:8]}"


def _trip() -> Trip:
    stage = Stage(
        id="T1", name="Tag 1", date=date(2026, 7, 1),
        waypoints=[Waypoint(id="G1", name="Start", lat=LAT, lon=LON, elevation_m=1900.0)],
    )
    return Trip(id=f"trip-2408-{uuid.uuid4().hex[:6]}", name="Robustheits-Trip", stages=[stage])


def _official() -> OfficialAlert:
    return OfficialAlert(
        source="test-2408", hazard="thunderstorm", level=3,
        label="Amtliche Gewitterwarnung (#2408)",
    )


# ── AC-1: richtungsbewusste Katalog-Primitive ─────────────────────────────


@pytest.mark.parametrize(
    ("field", "direction", "expected"),
    [
        ("temp_min_c", "decrease", "temperature_cold"),
        ("temp_min_c", "increase", "temperature"),
        ("wind_max_kmh", "increase", "wind"),
        ("wind_max_kmh", "decrease", "wind"),
    ],
)
def test_ac1_katalog_primitive_loest_richtungsbewusst_auf(field, direction, expected):
    from app.metric_catalog import metric_id_for_field_direction

    assert metric_id_for_field_direction(field, direction) == expected
    # Der Renderer-Verweis liefert dasselbe (Name bleibt für alert_test_service).
    assert _resolve_metric_id(field, direction) == expected


def test_ac1_cmp_der_gewaehlten_seite_passt_zur_richtung():
    from app.metric_catalog import metric_id_for_field_direction

    assert get_metric(metric_id_for_field_direction("temp_min_c", "decrease")).cmp == "unter"
    assert get_metric(metric_id_for_field_direction("temp_min_c", "increase")).cmp == "über"


# ── AC-9: strikte Fehler der Primitive ────────────────────────────────────


def test_ac9_unbekanntes_feld_wirft_keyerror():
    from app.metric_catalog import metric_id_for_field_direction

    with pytest.raises(KeyError):
        metric_id_for_field_direction("gibt_es_nicht", "increase")


def test_ac9_mehrdeutig_ohne_cmp_treffer_wirft_valueerror():
    """Zwei Metriken teilen ein Feld, beide cmp „über“ -> `decrease` findet
    keine „unter“-Seite: definierter Fehler statt Listenposition."""
    from app.metric_catalog import metric_id_for_field_direction

    basis = get_metric("wind")
    feld = next(iter(basis.summary_fields.values()))
    a = dataclasses.replace(basis, id="wind_a", cmp="über")
    b = dataclasses.replace(basis, id="wind_b", cmp="über")
    with pytest.raises(ValueError):
        metric_id_for_field_direction(feld, "decrease", _registry=[a, b])


def test_ac9_richtungsblinde_primitive_bleibt_fail_soft(caplog):
    with caplog.at_level(logging.WARNING):
        assert metric_and_aggregation_for_field("gibt_es_nicht") is None


# ── AC-2: Trip-Renderer lässt unbekanntes Ereignis aus ────────────────────


def test_ac2_trip_renderer_laesst_unbekanntes_ereignis_aus(caplog):
    referenz = _trip_msg([_known_change()])
    with caplog.at_level(logging.WARNING):
        gemischt = _trip_msg([_known_change(), _unknown_change()])

    assert [e.metric_id for e in gemischt.events] == [e.metric_id for e in referenz.events]
    assert len(gemischt.events) == 1
    assert _texte(gemischt) == _texte(referenz), "Texte bekannter Felder müssen byte-identisch bleiben"
    assert "gibt_es_nicht" in caplog.text, "Ausgelassenes Ereignis muss im Warn-Log stehen"


# ── AC-3: Orts-/Compare-Renderer lässt unbekanntes Ereignis aus ───────────


def test_ac3_mehrorte_renderer_laesst_unbekanntes_ereignis_aus(caplog):
    hy, to = _point("Hyeres"), _point("Toulon")
    referenz = _multi_msg([
        ("Hyeres", [_known_change()], hy),
        ("Toulon", [_known_change()], to),
    ])
    with caplog.at_level(logging.WARNING):
        gemischt = _multi_msg([
            ("Hyeres", [_known_change()], hy),
            ("Toulon", [_known_change(), _unknown_change()], to),
        ])

    assert len(gemischt.events) == 2
    assert _texte(gemischt) == _texte(referenz), "Texte bekannter Felder müssen byte-identisch bleiben"
    assert "gibt_es_nicht" in caplog.text


# ── AC-4 / AC-5: Leer-Prüfung im Trip-Versand ─────────────────────────────


def test_ac4_nur_unbekannte_ereignisse_mit_amtlicher_warnung_stellt_warnung_zu():
    from output.renderers.alert.official_alerts import _display_label

    alert = _official()
    mails: list = []
    result = NotificationService(_settings(), _user()).send_deviation_alert(
        _trip(), [_segment_weather(wind_max_kmh=60.0)], [_unknown_change()], {"email"},
        official_notices=[(alert, ["1"])],
        mail_sink=lambda subject, body: mails.append((subject, body)),
    )

    assert len(mails) == 1, "Die amtliche Warnung muss trotz unauflösbarer Δ-Ereignisse ankommen"
    assert _display_label(alert) in mails[0][1]
    assert result.sent is True


def test_ac5_nur_unbekannte_ereignisse_ohne_amtliche_warnung_sendet_nichts(caplog):
    mails: list = []
    with caplog.at_level(logging.WARNING):
        result = NotificationService(_settings(), _user()).send_deviation_alert(
            _trip(), [_segment_weather(wind_max_kmh=60.0)], [_unknown_change()], {"email"},
            mail_sink=lambda subject, body: mails.append((subject, body)),
        )

    assert mails == [], "Keine leere Alarm-Mail"
    assert result.sent is False
    assert result.sent_channels == []
    assert "gibt_es_nicht" in caplog.text


# ── AC-6: Leer-Prüfung im Orts-Versand ────────────────────────────────────


def test_ac6_ortsalarm_nur_unbekannte_ereignisse_sendet_nichts():
    mails: list = []
    result = NotificationService(_settings(), _user()).send_multi_location_deviation_alert(
        [("Hyeres", [_point("Hyeres")], [_unknown_change()])], {"email"},
        mail_sink=lambda subject, body: mails.append((subject, body)), preset=None,
    )

    assert mails == []
    assert result.sent is False


def test_ac6_ortsalarm_mit_einem_auflösbaren_ort_wird_versendet():
    mails: list = []
    result = NotificationService(_settings(), _user()).send_multi_location_deviation_alert(
        [
            ("Hyeres", [_point("Hyeres")], [_known_change()]),
            ("Toulon", [_point("Toulon")], [_unknown_change()]),
        ],
        {"email"},
        mail_sink=lambda subject, body: mails.append((subject, body)), preset=None,
    )

    assert len(mails) == 1
    assert result.sent is True


# ── AC-7: Ampel auf temp_min_c bleibt auf der Kälteseite ──────────────────


@pytest.mark.parametrize(("art", "direction"), [("verschaerfung", "decrease"),
                                                 ("entwarnung", "increase")])
def test_ac7_ampel_ereignis_auf_tiefsttemperatur_bleibt_kaelteseite(art, direction):
    ch = WeatherChange(
        metric="temp_min_c", old_value=2.0, new_value=8.0, delta=6.0, threshold=3.0,
        severity=ChangeSeverity.MODERATE, direction=direction, segment_id="1",
        stufe_von="orange", stufe_bis="green", art=art,
    )
    assert _metric_id_of(ch) == "temperature_cold"
