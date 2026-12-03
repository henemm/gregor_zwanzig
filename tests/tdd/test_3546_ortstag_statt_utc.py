"""TDD RED — Issue #3546: Kalendertag nach Ortszeit statt UTC.

SPEC: docs/specs/modules/fix_3546_ortstag_statt_utc.md (AC-1 bis AC-9)

Ist-Stand (gemessen):
- ``trip_selection.resolve_active_target``/``resolve_trip_only_target``
  vergleichen ``end_date`` eines Ortsvergleichs mit ``now_utc.date()``. Ein
  Vergleich in Los Angeles gilt um 20:00 Ortszeit an seinem letzten Tag schon
  als abgelaufen (UTC ist Folgetag); einer in Auckland gilt kurz nach
  Ortsmitternacht noch als aktiv (UTC ist Vortag).
- ``stage_weather._derive_is_day`` filtert Stundenwerte nach dem UTC-Datum
  statt dem Ortsdatum der Etappe: Neuseeland verliert die Morgenstunden,
  Los Angeles die Abendstunden.

Vertrag (ab diesem RED-Commit bindend, Spec Implementation Details):
    resolve_active_target(trips, presets, now_utc, *, channel, all_locations, ...)
    resolve_trip_only_target(trips, presets, now_utc, *, all_locations, ...)
    resolve_command_target(key, trips, presets, now_utc, *, channel, all_locations, ...)
    _derive_is_day(weather_list, stage_date, tz)

Testpolitik: echte Orte (SavedLocation mit IANA-Zone), echte Presets-Dateien
unter der per conftest umgeleiteten Datenwurzel, echter
``TripCommandProcessor``. Gepatcht wird nur der Transport (Telegram-Senden,
Premium-SMS-Senden), die Chat-Zuordnung und die Uhr (freezegun).
"""
from __future__ import annotations

import json
import logging
import shutil
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from app.config import Settings  # noqa: E402
from app.loader import get_briefings_dir, get_data_dir, save_location, save_trip  # noqa: E402
from app.models import (  # noqa: E402
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    TripReportConfig,
    TripSegment,
)
from app.trip import Stage, Trip, Waypoint  # noqa: E402
from app.user import SavedLocation  # noqa: E402
from services.trip_command_processor import InboundMessage, TripCommandProcessor  # noqa: E402

KEIN_KANDIDAT = "Kein aktiver Trip und kein aktives Orte-Abo gefunden"
KEIN_KANDIDAT_EN = "No active trip or locations subscription found"  # Premium-SMS/EN-Wort

# Feste Zeitpunkte (Dezember: Los Angeles PST = UTC-8, Auckland NZDT = UTC+13)
LA_TAG = date(2026, 12, 3)
LA_ABEND_UTC = datetime(2026, 12, 4, 4, 0, tzinfo=timezone.utc)  # 20:00 PST am 03.12.
AKL_TAG_GESTERN = date(2026, 12, 3)
AKL_NACH_MITTERNACHT_UTC = datetime(2026, 12, 3, 11, 30, tzinfo=timezone.utc)  # 00:30 NZDT am 04.12.


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def _ort(oid: str, name: str, lat: float, lon: float, tz: str | None) -> SavedLocation:
    return SavedLocation(id=oid, name=name, lat=lat, lon=lon, elevation_m=100, timezone=tz)


ORT_LA = _ort("loc-la", "Los Angeles", 34.05, -118.24, "America/Los_Angeles")
ORT_AKL = _ort("loc-akl", "Auckland", -36.85, 174.76, "Pacific/Auckland")
ORT_WIEN = _ort("loc-wien", "Wien", 48.21, 16.37, "Europe/Vienna")
ORT_KORSIKA = _ort("loc-korsika", "Corte", 42.31, 9.15, "Europe/Paris")
ALLE_ORTE = {o.id: o for o in (ORT_LA, ORT_AKL, ORT_WIEN, ORT_KORSIKA)}


def _preset_dict(name: str, ort: SavedLocation, end_date: date, **felder) -> dict:
    d = {
        "id": f"p-{name}-{uuid.uuid4().hex[:6]}",
        "name": name,
        "kind": "vergleich",
        "schedule": "daily",
        "location_ids": [ort.id],
        "end_date": end_date.isoformat(),
    }
    d.update(felder)
    return d


def _trip_obj(name: str, start: date, lat: float = 47.0, lon: float = 11.0) -> Trip:
    return Trip(
        id=f"t-{name}",
        name=name,
        stages=[
            Stage(id=f"S{i}", name=f"Tag {i + 1}", date=start + timedelta(days=i),
                  waypoints=[Waypoint(id=f"W{i}", name="A", lat=lat, lon=lon, elevation_m=200)])
            for i in range(2)
        ],
    )


def _ziel_id(erg):
    if erg.kind == "vergleich":
        return erg.target["id"]
    if erg.kind == "route":
        return erg.target.id
    return None


# ═══════════════════════════ AC-1 ════════════════════════════════════════════


def test_ac1_los_angeles_abend_letzter_tag_ist_aktiv():
    """AC-1: 20:00 Ortszeit am letzten Tag (UTC schon Folgetag) -> aktives Ziel."""
    from services.trip_selection import resolve_active_target

    p = _preset_dict("Sierra", ORT_LA, LA_TAG)
    erg = resolve_active_target([], [p], LA_ABEND_UTC, channel="telegram",
                                all_locations=ALLE_ORTE)
    assert erg.kind == "vergleich" and erg.target["id"] == p["id"], (
        f"AC-1: Vergleich in Los Angeles gilt am Ortstag {LA_TAG} noch als aktiv: {erg!r}"
    )
    assert erg.text is None


def test_ac1_resolve_command_target_beide_kinds_los_angeles():
    """AC-1 ueber den geteilten Klassifizierer (pause = beide Kinds)."""
    from services.trip_selection import resolve_command_target

    p = _preset_dict("Sierra", ORT_LA, LA_TAG)
    erg = resolve_command_target("pause", [], [p], LA_ABEND_UTC, channel="telegram",
                                 all_locations=ALLE_ORTE)
    assert erg.kind == "vergleich" and erg.target["id"] == p["id"], erg


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


def test_ac2_auckland_nach_ortsmitternacht_ist_abgelaufen():
    """AC-2: 00:30 Ortszeit nach dem letzten Tag (UTC noch Vortag) -> kein Ziel."""
    from services.trip_selection import resolve_active_target

    p = _preset_dict("Waitakere", ORT_AKL, AKL_TAG_GESTERN)
    erg = resolve_active_target([], [p], AKL_NACH_MITTERNACHT_UTC, channel="telegram",
                                all_locations=ALLE_ORTE)
    assert erg.kind is None and erg.target is None, (
        f"AC-2: Vergleich in Auckland ist am Ortstag 04.12. abgelaufen: {erg!r}"
    )
    assert KEIN_KANDIDAT in (erg.text or ""), erg.text


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


def test_ac3_trip_only_los_angeles_aktiver_vergleich_meldet_kein_aktives_ziel():
    """AC-3: kein Trip, Vergleich am Ortstag aktiv -> 'kein aktives Ziel'
    (nicht 'kein Kandidat' wie beim UTC-Tag)."""
    from services.trip_selection import resolve_trip_only_target

    p = _preset_dict("Sierra", ORT_LA, LA_TAG)
    erg = resolve_trip_only_target([], [p], LA_ABEND_UTC, all_locations=ALLE_ORTE)
    assert erg.kind is None
    assert KEIN_KANDIDAT not in (erg.text or ""), (
        f"AC-3: aktiver Vergleich (Ortstag) darf nicht als 'kein Kandidat' gelten: {erg.text!r}"
    )


def test_ac3_trip_only_auckland_abgelaufener_vergleich_meldet_kein_kandidat():
    from services.trip_selection import resolve_trip_only_target

    p = _preset_dict("Waitakere", ORT_AKL, AKL_TAG_GESTERN)
    erg = resolve_trip_only_target([], [p], AKL_NACH_MITTERNACHT_UTC, all_locations=ALLE_ORTE)
    assert erg.kind is None
    assert KEIN_KANDIDAT in (erg.text or ""), (
        f"AC-3: abgelaufener Vergleich (Ortstag) -> 'kein Kandidat': {erg.text!r}"
    )


def test_ac3_trip_only_mit_aktivem_trip_bleibt_trip():
    from services.trip_selection import resolve_trip_only_target

    trip = _trip_obj("Sierra", LA_TAG - timedelta(days=1), lat=34.05, lon=-118.24)
    p = _preset_dict("Sierra-V", ORT_LA, LA_TAG)
    erg = resolve_trip_only_target([trip], [p], LA_ABEND_UTC, all_locations=ALLE_ORTE)
    assert erg.kind == "route" and erg.target is trip


# ═══════════════════════════ AC-4 (Kanaele) ══════════════════════════════════


@pytest.fixture
def nutzer():
    created: list[str] = []

    def _new() -> str:
        uid = f"tdd-3546-{uuid.uuid4().hex[:8]}"
        created.append(uid)
        d = get_data_dir(uid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "user.json").write_text(json.dumps({"id": uid, "tier": "premium"}))
        save_location(ORT_LA, uid)
        return uid

    yield _new
    for uid in created:
        shutil.rmtree(get_briefings_dir(uid).parent, ignore_errors=True)


def _preset_datei(uid: str, name: str, end_date: date) -> dict:
    p = _preset_dict(name, ORT_LA, end_date, user_id=uid, previous_schedule="",
                     created_at="2026-09-01T08:00:00Z")
    d = get_briefings_dir(uid)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{p['id']}.json").write_text(json.dumps(p, indent=2), encoding="utf-8")
    return p


def _process_recorder(monkeypatch) -> list[InboundMessage]:
    calls: list[InboundMessage] = []
    original = TripCommandProcessor.process

    def _rec(self, msg):
        calls.append(msg)
        return original(self, msg)

    monkeypatch.setattr(TripCommandProcessor, "process", _rec)
    return calls


def _hat_vergleich_adressiert(calls: list[InboundMessage], preset_id: str) -> bool:
    return any(m.resolved_kind == "vergleich" and m.resolved_preset_id == preset_id
               for m in calls)


def test_ac4_telegram_eingang_los_angeles_abend_adressiert_vergleich(monkeypatch, nutzer):
    uid = nutzer()
    p = _preset_datei(uid, "Sierra", LA_TAG)
    sent: list[str] = []
    monkeypatch.setattr("app.loader.lookup_user_by_telegram_chat_id",
                        lambda chat_id, data_dir="data": uid)
    monkeypatch.setattr("services.notification_service.TelegramOutput.send",
                        lambda self, subject, body, **kw: sent.append(body) or 1)
    calls = _process_recorder(monkeypatch)
    from services.inbound_telegram_reader import InboundTelegramReader

    settings = Settings(telegram_bot_token="fake:token", telegram_chat_id="12345")
    update = {"update_id": 1, "message": {"chat": {"id": 12345}, "text": "pause",
                                          "date": int(LA_ABEND_UTC.timestamp())}}
    with freeze_time(LA_ABEND_UTC):
        InboundTelegramReader()._process_update(update, settings)

    assert not any(k in (b or "") for b in sent for k in (KEIN_KANDIDAT, KEIN_KANDIDAT_EN)), (
        f"AC-4 Telegram: Vergleich am Ortstag aktiv, keine Kein-Kandidat-Antwort: {sent!r}"
    )
    assert _hat_vergleich_adressiert(calls, p["id"]), calls


def _knopf_klick(monkeypatch, uid: str, data: str) -> tuple[list[str], list[InboundMessage]]:
    """Echter Telegram-Knopf-Pfad (callback_query) bis zur Antwort, die die
    angeklickte Nachricht ersetzt; nur die Telegram-HTTP-Grenze ist ersetzt."""
    edits: list[str] = []
    monkeypatch.setattr("app.loader.lookup_user_by_telegram_chat_id",
                        lambda chat_id, data_dir="data": uid)
    monkeypatch.setattr("output.channels.telegram.TelegramOutput.edit_message_text",
                        lambda self, chat_id, message_id, text, reply_markup=None:
                        edits.append(text))
    monkeypatch.setattr("output.channels.telegram.TelegramOutput.answer_callback_query",
                        lambda self, callback_query_id, text=None: None)
    monkeypatch.setattr("services.notification_service.TelegramOutput.send",
                        lambda self, subject, body, **kw: 1)
    calls = _process_recorder(monkeypatch)
    from services.inbound_telegram_reader import InboundTelegramReader

    settings = Settings(telegram_bot_token="fake:token", telegram_chat_id="12345")
    update = {"update_id": 2, "callback_query": {
        "id": "cq-3546", "data": data,
        "message": {"chat": {"id": 12345}, "message_id": 77,
                    "date": int(LA_ABEND_UTC.timestamp())},
    }}
    with freeze_time(LA_ABEND_UTC):
        InboundTelegramReader()._process_update(update, settings)
    return edits, calls


def test_ac4_telegram_knopf_pause_los_angeles_abend_adressiert_vergleich(monkeypatch, nutzer):
    """AC-4 Telegram-Knopf ``act_pause`` (resolve_active_target): 20:00 Ortszeit
    LA am letzten Tag -> der Vergleich wird pausiert, keine Kein-Kandidat-Antwort."""
    uid = nutzer()
    p = _preset_datei(uid, "Sierra", LA_TAG)
    edits, calls = _knopf_klick(monkeypatch, uid, "act_pause")

    assert edits, "AC-4 Knopf: die angeklickte Nachricht muss eine Antwort erhalten"
    assert not any(k in e for e in edits for k in (KEIN_KANDIDAT, KEIN_KANDIDAT_EN)), (
        f"AC-4 Knopf pause: Vergleich am Ortstag aktiv, keine Kein-Kandidat-Antwort: {edits!r}"
    )
    assert any(m.trip_name == "Sierra" for m in calls), (
        f"AC-4 Knopf pause: der Vergleich 'Sierra' muss adressiert werden: {calls!r}"
    )
    gespeichert = json.loads((get_briefings_dir(uid) / f"{p['id']}.json").read_text())
    assert gespeichert.get("schedule") != "daily", (
        f"AC-4 Knopf pause: Vergleich muss danach pausiert sein: {gespeichert!r}"
    )


def test_ac4_telegram_knopf_trip_only_los_angeles_abend_meldet_kein_aktives_ziel(
    monkeypatch, nutzer,
):
    """AC-4 Telegram-Knopf ``act_skip`` (resolve_trip_only_target): kein Trip,
    Vergleich am Ortstag LA aktiv -> 'kein aktives Ziel' (nicht 'kein Kandidat',
    wie es der UTC-Tag 04.12. ergaebe)."""
    uid = nutzer()
    _preset_datei(uid, "Sierra", LA_TAG)
    edits, calls = _knopf_klick(monkeypatch, uid, "act_skip")

    assert edits, "AC-4 Knopf: die angeklickte Nachricht muss eine Antwort erhalten"
    assert not any(k in e for e in edits for k in (KEIN_KANDIDAT, KEIN_KANDIDAT_EN)), (
        f"AC-4 Knopf skip: aktiver Vergleich (Ortstag) ist kein 'kein Kandidat': {edits!r}"
    )
    assert calls == [], f"ohne aktiven Trip darf kein Befehl laufen: {calls!r}"


class _LernAntwort:
    def __init__(self, user_id: str):
        self._uid = user_id

    def json(self):
        return {"user_id": self._uid}


def test_ac4_premium_sms_eingang_los_angeles_abend_adressiert_vergleich(monkeypatch, nutzer):
    uid = nutzer()
    p = _preset_datei(uid, "Sierra", LA_TAG)
    sent: list[str] = []
    from output.channels.premium_sms import PremiumSmsOutput

    from tests.helpers.sms_empfaenger import profil_rueckadresse

    profil_rueckadresse(uid, "+491701234567")
    monkeypatch.setattr(PremiumSmsOutput, "__init__", lambda self, settings, recipient=None: None)
    monkeypatch.setattr(PremiumSmsOutput, "send",
                        lambda self, subject, body, **kw: sent.append(body))
    calls = _process_recorder(monkeypatch)
    from services.inbound_sms_reader import InboundSmsReader

    with freeze_time(LA_ABEND_UTC):
        InboundSmsReader()._verarbeite_befehl(
            Settings(), "pause", "+491701234567", _LernAntwort(uid),
        )

    assert not any(k in (b or "") for b in sent for k in (KEIN_KANDIDAT, KEIN_KANDIDAT_EN)), (
        f"AC-4 Premium-SMS: Vergleich am Ortstag aktiv: {sent!r}"
    )
    assert _hat_vergleich_adressiert(calls, p["id"]), calls


def test_ac4_sms_befehl_ergebnis_los_angeles_abend_adressiert_vergleich(monkeypatch, nutzer):
    uid = nutzer()
    p = _preset_datei(uid, "Sierra", LA_TAG)
    calls = _process_recorder(monkeypatch)
    from services.inbound_sms_reader import InboundSmsReader

    with freeze_time(LA_ABEND_UTC):
        res = InboundSmsReader()._befehl_ergebnis(
            "pause", "+491701234567", uid, "sms", LA_ABEND_UTC, "de",
        )
    assert KEIN_KANDIDAT not in (res.confirmation_body or ""), (
        f"AC-4 SMS: Vergleich am Ortstag aktiv: {res.confirmation_body!r}"
    )
    assert _hat_vergleich_adressiert(calls, p["id"]), calls


def test_ac4_befehlsverarbeiter_namensgleichheit_nutzt_ortstag(nutzer):
    """AC-4 Mail/Befehlsverarbeiter: Trip und Vergleich gleichen Namens; der
    Vergleich ist am Ortstag (LA) noch aktiv -> Rueckfrage (mehrdeutig) statt
    stiller Trip-Wahl, wie es der UTC-Tag (Vergleich abgelaufen) ergaebe."""
    uid = nutzer()
    _preset_datei(uid, "Sierra", LA_TAG)
    tid = f"trip-{uuid.uuid4().hex[:8]}"
    trip = Trip(
        id=tid, name="Sierra",
        stages=[Stage(id=f"S{i}", name=f"Tag {i + 1}", date=LA_TAG - timedelta(days=1) + timedelta(days=i),
                      waypoints=[Waypoint(id=f"W{i}", name="A", lat=34.05, lon=-118.24,
                                          elevation_m=200)])
                for i in range(3)],
        report_config=TripReportConfig(trip_id=tid),
    )
    save_trip(trip, uid)

    msg = InboundMessage(channel="email", trip_name="Sierra", body="status",
                         sender="x@example.org", received_at=LA_ABEND_UTC, user_id=uid)
    with freeze_time(LA_ABEND_UTC):
        res = TripCommandProcessor().process(msg)
    body = res.confirmation_body or ""
    assert res.command == "mehrdeutig" and "Sierra" in body and "(" in body, (
        f"AC-4 Befehlsverarbeiter: Namensgleichheit am Ortstag -> Rueckfrage mit "
        f"Trip UND Vergleich: {res!r}"
    )


# ═══════════════════════════ AC-5 / AC-6 (is_day) ════════════════════════════


def _segment_wetter(punkte: list[tuple[datetime, int]]) -> SegmentWeatherData:
    t0 = punkte[0][0]
    seg = TripSegment(
        segment_id=1, start_point=GPXPoint(lat=0.0, lon=0.0), end_point=GPXPoint(lat=0.0, lon=0.0),
        start_time=t0, end_time=t0 + timedelta(hours=2), duration_hours=2.0,
        distance_km=5.0, ascent_m=100.0, descent_m=100.0,
    )
    ts = NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO if hasattr(Provider, "OPENMETEO")
                          else list(Provider)[0], model="test", grid_res_km=1.0),
        data=[ForecastDataPoint(ts=ts_, is_day=flag) for ts_, flag in punkte],
    )
    return SegmentWeatherData(segment=seg, timeseries=ts, aggregated=SegmentWeatherSummary(),
                              fetched_at=t0, provider="openmeteo")


def test_ac5_auckland_morgenstunden_zaehlen_zum_etappentag():
    """AC-5: Etappe 04.12. Auckland. 07:00 NZDT = 03.12. 18:00 UTC (Tag);
    01:00 NZDT am 05.12. = 04.12. 12:00 UTC (Nacht). UTC-Filter saehe nur
    die Nacht (0), Ortstag-Filter nur den Morgen (1)."""
    from services.stage_weather import _derive_is_day

    sw = _segment_wetter([
        (datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc), 1),
        (datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc), 0),
    ])
    assert _derive_is_day([sw], date(2026, 12, 4), ZoneInfo("Pacific/Auckland")) == 1


def test_ac6_los_angeles_abendstunden_zaehlen_zum_etappentag():
    """AC-6: Etappe 03.12. Los Angeles. 17:00 PST = 04.12. 01:00 UTC (Tag);
    22:00 PST am 02.12. = 03.12. 06:00 UTC (Nacht)."""
    from services.stage_weather import _derive_is_day

    sw = _segment_wetter([
        (datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc), 1),
        (datetime(2026, 12, 3, 6, 0, tzinfo=timezone.utc), 0),
    ])
    assert _derive_is_day([sw], date(2026, 12, 3), ZoneInfo("America/Los_Angeles")) == 1


def test_ac5_wirkt_ueber_compute_one_stage_mit_etappenzone():
    """AC-5 dort, wo es wirkt: ``_compute_one_stage`` muss die Ortszone der
    Etappe (Neuseeland) an ``_derive_is_day`` geben, nicht UTC."""
    from services.stage_weather import _compute_one_stage

    stage_tag = date(2026, 12, 4)
    trip = Trip(
        id="t-nz", name="Te Araroa",
        stages=[Stage(id="S1", name="Tag 1", date=stage_tag,
                      waypoints=[Waypoint(id="W1", name="A", lat=-36.85, lon=174.76, elevation_m=50),
                                 Waypoint(id="W2", name="B", lat=-36.80, lon=174.70, elevation_m=60)])],
        report_config=TripReportConfig(trip_id="t-nz"),
    )
    sw = _segment_wetter([
        (datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc), 1),
        (datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc), 0),
    ])
    for pt in sw.timeseries.data:
        pt.t2m_c = 15.0
        pt.wind10m_kmh = 10.0
    out = _compute_one_stage(trip, trip.stages[0], [sw.segment], [sw])
    assert out is not None, "Etappe muss berechnet werden"
    assert out["weather_summary"]["is_day"] == 1, out


# ═══════════════════════════ AC-7 (Mitteleuropa unveraendert) ════════════════


@pytest.mark.parametrize("ort", [ORT_WIEN, ORT_KORSIKA], ids=["wien", "korsika"])
def test_ac7_mitteleuropa_zielaufloesung_unveraendert(ort):
    from services.trip_selection import resolve_active_target

    tag = date(2026, 7, 10)
    p = _preset_dict("Alpen", ort, tag)
    abends = datetime(2026, 7, 10, 21, 30, tzinfo=timezone.utc)  # 23:30 Ortszeit
    folgetag = datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc)
    a = resolve_active_target([], [p], abends, channel="telegram", all_locations=ALLE_ORTE)
    b = resolve_active_target([], [p], folgetag, channel="telegram", all_locations=ALLE_ORTE)
    assert a.kind == "vergleich", a
    assert b.kind is None and KEIN_KANDIDAT in (b.text or ""), b


@pytest.mark.parametrize("tzname", ["Europe/Vienna", "Europe/Paris"], ids=["wien", "korsika"])
def test_ac7_mitteleuropa_is_day_unveraendert(tzname):
    from services.stage_weather import _derive_is_day

    sw = _segment_wetter([
        (datetime(2026, 7, 10, 2, 0, tzinfo=timezone.utc), 0),
        (datetime(2026, 7, 10, 10, 0, tzinfo=timezone.utc), 1),
    ])
    assert _derive_is_day([sw], date(2026, 7, 10), ZoneInfo(tzname)) == 1
    nacht = _segment_wetter([(datetime(2026, 1, 15, 2, 0, tzinfo=timezone.utc), 0)])
    assert _derive_is_day([nacht], date(2026, 1, 15), ZoneInfo(tzname)) == 0


# ═══════════════════════════ AC-8 (laut scheitern) ═══════════════════════════


def test_ac8_resolve_active_target_ohne_orte_scheitert_laut():
    from services.trip_selection import resolve_active_target

    with pytest.raises(TypeError):
        resolve_active_target([], [], LA_ABEND_UTC, channel="telegram")


def test_ac8_resolve_trip_only_target_ohne_orte_scheitert_laut():
    from services.trip_selection import resolve_trip_only_target

    with pytest.raises(TypeError):
        resolve_trip_only_target([], [], LA_ABEND_UTC)


def test_ac8_resolve_command_target_ohne_orte_scheitert_laut():
    from services.trip_selection import resolve_command_target

    with pytest.raises(TypeError):
        resolve_command_target("status", [], [], LA_ABEND_UTC, channel="telegram")


def test_ac8_derive_is_day_ohne_zone_scheitert_laut():
    from services.stage_weather import _derive_is_day

    sw = _segment_wetter([(datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc), 1)])
    with pytest.raises(TypeError):
        _derive_is_day([sw], date(2026, 12, 4))


def test_ac8_ohne_aufloesbare_zone_gilt_utc_mit_warnung(caplog):
    """Ort-Kennung zeigt ins Leere -> UTC-Tag und Warnung im Protokoll."""
    from services.trip_selection import resolve_active_target

    p = _preset_dict("Geist", ORT_LA, LA_TAG, location_ids=["loc-gibt-es-nicht"],
                     id=f"p-geist-{uuid.uuid4().hex[:8]}")
    with caplog.at_level(logging.WARNING):
        erg = resolve_active_target([], [p], LA_ABEND_UTC, channel="telegram",
                                    all_locations=ALLE_ORTE)
    # UTC-Tag ist der 04.12. > end_date 03.12. -> abgelaufen
    assert erg.kind is None and KEIN_KANDIDAT in (erg.text or ""), erg
    assert any("Zeitzone" in r.getMessage() for r in caplog.records), caplog.text


# ═══════════════════════════ AC-9 (Waechter-Register) ════════════════════════


def test_ac9_register_ohne_offen_3546():
    """AC-9: die drei OFFEN(#3546)-Eintraege sind aus dem Zeitzonen-Register
    entfernt (Schrumpf-Ratsche des Waechters bleibt gruen, eigener Lauf)."""
    sys.path.insert(0, str(REPO_ROOT / "tests"))
    import test_output_timezone_guard as waechter

    offen = {k: v for k, v in waechter.KNOWN_VIOLATIONS.items() if "OFFEN(#3546)" in v}
    assert not offen, f"AC-9: noch offene #3546-Eintraege im Register: {sorted(offen)}"
