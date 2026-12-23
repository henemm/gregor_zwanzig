"""TDD RED -- Staging-Wetter-Anker setzen, Python-Core-Seite (Issue #2244).

SPEC: docs/specs/modules/feat_2244_staging_wetter_anker.md
      (AC-1 Core-Seite, AC-2 .. AC-9, AC-11 Core-Seite; AC-10 steht in
      tests/tdd/test_staging_pruefkonto_alarm_trip.py, AC-1/5/11/12 Go-Seite in
      internal/router/staging_weather_anchor_route_test.go)

RED heute, warum: die Core-Route ``POST /api/_internal/staging/weather-anchor``
ist nicht registriert (404 auch in Staging-Lage) und
``services.staging_weather_anchor`` existiert nicht. Jeder Test geht ueber die
ECHTE FastAPI-App (``api.main.app`` inkl. Core-Auth-Middleware, der
TestClient traegt den gueltigen Header, tests/conftest.py) und scheitert
einzeln mit einer klaren Meldung; die Sperr-Tests (AC-1 Produktionslage)
sind heute bereits gruen (Route fehlt = 404) und bewachen nach GREEN die
Laufzeitsperre.

Mock-frei (CLAUDE.md): echte Trips/Presets/Orte/Snapshots/Zustandsdateien in
der pytest-isolierten ``get_data_dir()``-Basis (#1133); frische Werte kommen
aus dem offline ``FixtureProvider`` (autouse ``GZ_TEST_FIXTURE_DIR``, #346),
also deterministisch; der Alarm-Lauf ist der ECHTE Produktionsdienst
(``TripAlertService.check_all_trips`` bzw.
``CompareAlertService.check_all_compare_presets`` -- genau das, was
``/api/scheduler/alert-checks`` bzw. ``/compare-alert-checks`` aufrufen), die
Zustellung laeuft ueber die vorhandene ``mail_sink``-Naht statt SMTP.

Wichtige Fixtur-Entscheidung (gemessen, nicht angenommen): seit #2793 S2b
entscheidet fuer Boeen die PROFIL-AMPEL (Farbwechsel), nicht mehr ein
reines Zahlen-Delta. Damit "frisch = Anker + Delta" deterministisch einen
Alarm ausloest, tragen Trip und Vergleich eine Abo-Ampel, bei der jede Boee
>= 1 km/h gelb ist (Alarm ab gelb) und ein Anker <= 0 km/h gruen: Delta 40
gegen einen Frischwert von 1..40 km/h ist dann eine Verschaerfung, Delta 0
bleibt dieselbe Farbe (kein Sprung) -> kein Alarm. Ohne diese Ampel bliebe
ein Frischwert von 30 km/h gegen einen Anker von -10 km/h in der
Vorlagen-Ampel "gruen -> gruen" und es gaebe trotz Delta 40 keinen Alarm.

Uhr: keine eingefrorene Systemuhr (die Dienste lesen ``datetime.now``). Der
Trip liegt auf Reykjavik-Koordinaten (Zone UTC+0, Ortstag = UTC-Tag), seine
Etappe heute laeuft 00:05..23:55 Ortszeit; damit ist die Etappe zu jeder
Laufzeit ausser 23:55..24:00 UTC "heute und noch nicht vorbei".

Ausfuehren:
  uv run pytest tests/tdd/test_staging_weather_anchor.py -v
"""
from __future__ import annotations

import hashlib
import importlib
import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.loader import get_data_dir, get_data_root, get_snapshots_dir, save_location, save_trip
from app.models import MetricConfig, TripReportConfig, UnifiedWeatherDisplayConfig
from app.trip import Stage, Trip, Waypoint
from app.user import SavedLocation

from tests.helpers.alert_log_fixtures import read_log, settings_email_only
from tests.helpers.briefing_zeiten import (
    briefing_stunden_ausserhalb_des_vorlaufs,
    briefing_zeiten_fuer_trip,
)
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.ortstag import ortstag

PFAD = "/api/_internal/staging/weather-anchor"

# Reykjavik: Zone UTC+0 ganzjaehrig (tests/helpers/briefing_imminent_fixtures.py).
LAT, LON = 64.13, -21.90
TRIP_ZONE = ZoneInfo("Atlantic/Reykjavik")
VERGLEICH_ZONE = ZoneInfo("Europe/Vienna")

# Abo-Ampel: jede Boee >= 1 km/h ist gelb (= Alarm ab), <= 0 km/h gruen.
AMPEL_BOE = {
    "template": "allgemein",
    "metrics": {"gust": {"upper": {"yellow": 1, "orange": 500, "red": 900}, "alarm_ab": "yellow"}},
}
DELTA_ALARM = 40.0  # Spec AC-2: "gust_max_kmh +40"

# Die drei Orte decken die drei Fixture-Dateien des FixtureProvider ab
# (src/providers/fixture.py) -> drei unterschiedliche, feste Frischwerte.
ORT_I = ("loc-2244-i", "Innsbruck", 47.2692, 11.4041)
ORT_S = ("loc-2244-s", "Stubai", 47.1015, 11.2958)
ORT_Z = ("loc-2244-z", "Zillertal", 47.2190, 11.8767)
ORTE = (ORT_I, ORT_S, ORT_Z)

WARNUNGEN = {"quiet_hours_active", "briefing_due", "trip_paused", "preset_muted"}


# ───────────────────────────── Fixtur-Bausteine ─────────────────────────────


def _nutzer(prefix: str) -> str:
    """Echte, eindeutige user_id -- nie ``"default"``."""
    return f"tdd-2244-{prefix}-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def client(monkeypatch):
    """Echte App in Staging-Lage. Platzhalter-SMTP: nichts kann je an ein
    echtes Konto gehen."""
    monkeypatch.setenv("GZ_ENV", "staging")
    monkeypatch.setenv("GZ_SMTP_HOST", "dummy.invalid")
    monkeypatch.setenv("GZ_SMTP_USER", "dummy")
    monkeypatch.setenv("GZ_SMTP_PASS", "dummy")
    monkeypatch.setenv("GZ_MAIL_TO", "dummy@example.invalid")
    from api.main import app

    return TestClient(app)


def _stage(i: int, tag: date) -> Stage:
    """Etappe mit ZWEI Wegpunkten (sonst liefert ``convert_trip_to_segments``
    keine Segmente), Ganztagesfenster 00:05..23:55 Ortszeit."""
    return Stage(
        id=f"T{i}", name=f"Tag {i}", date=tag,
        waypoints=[
            Waypoint(id=f"T{i}-a", name="Start", lat=LAT, lon=LON,
                     elevation_m=100.0, arrival_override="00:05"),
            Waypoint(id=f"T{i}-b", name="Ziel", lat=LAT + 0.05, lon=LON + 0.05,
                     elevation_m=300.0, arrival_override="23:55"),
        ],
    )


def _trip(trip_id: str, tage: list[date], *, cooldown: int = 0) -> Trip:
    """Trip mit scharfer Boeen-Ampel; Briefing-Zeiten ausserhalb des
    60-Minuten-Vorlaufs (#1594), amtliche Warnungen aus -- Vorbedingungen,
    keine Zusicherungen."""
    trip = Trip(
        id=trip_id, name=f"Anker {trip_id}", stages=[_stage(i, t) for i, t in enumerate(tage, 1)],
        official_warnings=None, corridors=[],
        display_config=UnifiedWeatherDisplayConfig(
            trip_id=trip_id,
            metrics=[MetricConfig(metric_id="gust", enabled=True)],
            metric_alert_levels={"wind_gust": "standard"},
            ampel=AMPEL_BOE,
        ),
    )
    morgen, abend = briefing_zeiten_fuer_trip(trip)
    trip.report_config = TripReportConfig(
        trip_id=trip_id, send_email=True, alert_on_changes=True,
        morning_time=morgen, evening_time=abend,
    )
    trip.alert_cooldown_minutes = cooldown
    trip.official_alert_triggers_enabled = False
    return trip


def _heute() -> date:
    return ortstag(LAT, LON)


def _lege_trip_an(uid: str, trip_id: str = "trip-2244", tage: list[date] | None = None, **kw) -> Trip:
    trip = _trip(trip_id, tage if tage is not None else [_heute(), _heute() + timedelta(days=1)], **kw)
    save_trip(trip, user_id=uid)
    return trip


def _preset(preset_id: str, loc_ids: list[str], **extra) -> dict:
    morgen, abend = briefing_stunden_ausserhalb_des_vorlaufs(VERGLEICH_ZONE)
    preset = {
        "id": preset_id, "name": preset_id, "user_id": "unused",
        "location_ids": list(loc_ids), "schedule": "daily", "weekday": 4,
        "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16, "empfaenger": [],
        "created_at": "2026-11-29T00:00:00Z",
        "morning_time": f"{morgen:02d}:00:00", "evening_time": f"{abend:02d}:00:00",
        "display_config": {"ampel": AMPEL_BOE},
    }
    preset.update(extra)
    return preset


def _lege_vergleich_an(uid: str, preset_id: str = "cp-2244", orte=ORTE, **extra) -> dict:
    for loc_id, name, lat, lon in orte:
        save_location(
            SavedLocation(id=loc_id, name=name, lat=lat, lon=lon, elevation_m=800), user_id=uid,
        )
    preset = _preset(preset_id, [o[0] for o in orte], **extra)
    write_compare_briefings(get_data_dir(uid), [preset])
    return preset


def _setze(client: TestClient, uid: str, **body):
    """Der Aufruf, den der Go-Proxy weiterreicht: user_id als Query."""
    return client.post(PFAD, params={"user_id": uid}, json=body)


def _trip_anker(client, uid, trip_id, delta=DELTA_ALARM, **extra):
    return _setze(client, uid, surface="trip", entity_id=trip_id,
                  deltas={"gust_max_kmh": delta}, **extra)


def _vergleich_anker(client, uid, preset_id, loc_id, delta=DELTA_ALARM, **extra):
    return _setze(client, uid, surface="compare", entity_id=preset_id, location_id=loc_id,
                  deltas={"gust_max_kmh": delta}, **extra)


def _ok(antwort, ac: str) -> dict:
    assert antwort.status_code == 200, (
        f"{ac}: Staging-Aufruf muss 200 liefern, war {antwort.status_code} {antwort.text[:300]} "
        f"-- Route {PFAD} fehlt oder lehnt den gueltigen Aufruf ab."
    )
    return antwort.json()


def _alle_texte(wert) -> list[str]:
    """Alle Strings einer JSON-Antwort (Fehlerkennung darf in ``code``,
    ``error`` oder ``detail`` stehen -- die Spec legt die Kennung fest, nicht
    den Behaelter)."""
    if isinstance(wert, str):
        return [wert]
    if isinstance(wert, dict):
        return [t for v in wert.values() for t in _alle_texte(v)]
    if isinstance(wert, list):
        return [t for v in wert for t in _alle_texte(v)]
    return []


def _fehler(antwort, status: int, kennung: str, ac: str) -> None:
    assert antwort.status_code == status, (
        f"{ac}: erwartet {status} ({kennung}), war {antwort.status_code} {antwort.text[:300]}"
    )
    try:
        texte = _alle_texte(antwort.json())
    except ValueError:
        texte = [antwort.text]
    assert kennung in texte, f"{ac}: Fehlerkennung {kennung!r} fehlt in {antwort.text[:300]}"


def _stand(uid: str, *, mit_diagnose: bool = False) -> dict[str, str]:
    """Pfad -> sha256 aller Dateien des Nutzers. ``diagnostics/`` (Abruf-
    Kontingent) zaehlt nur auf Wunsch: Anker und Zustand stehen ausserhalb."""
    d = get_data_dir(uid)
    if not d.exists():
        return {}
    return {
        str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file() and not p.name.endswith(".lock")
        and (mit_diagnose or p.relative_to(d).parts[0] != "diagnostics")
    }


def _frisch_je_segment(uid: str, segmente) -> list[float]:
    """Der Frischwert, den der Detektor fuer diese Segmente sieht: derselbe
    Abruf wie ``TripAlertService._fetch_fresh_weather`` (FixtureProvider,
    deterministisch)."""
    from providers.base import get_provider
    from services.segment_weather import SegmentWeatherService

    svc = SegmentWeatherService(get_provider("openmeteo"))
    return [
        svc.fetch_segment_weather(
            s.segment, enrich_ensemble=False, enrich_snow=False,
            priority="alert_check", user_id=uid,
        ).aggregated.gust_max_kmh
        for s in segmente
    ]


def _trip_lauf(uid: str):
    """Ein echter Abweichungs-Alarm-Lauf (Kern von /api/scheduler/alert-checks)."""
    from services.trip_alert import TripAlertService

    mails: list[tuple[str, str]] = []
    ergebnis = TripAlertService(
        settings=settings_email_only(), user_id=uid,
        mail_sink=lambda subject, body: mails.append((subject, body)),
    ).check_all_trips()
    return ergebnis, mails


def _vergleich_lauf(uid: str):
    """Ein echter Compare-Alarm-Lauf (Kern von /api/scheduler/compare-alert-checks)
    mit der Produktions-Wetterquelle (``CompareLocationWeatherSource``)."""
    from services.compare_alert import CompareAlertService

    mails: list[tuple[str, str]] = []
    sent = CompareAlertService(
        settings=settings_email_only(), user_id=uid,
        mail_sink=lambda subject, body: mails.append((subject, body)),
    ).check_all_compare_presets()
    return sent, mails


def _boeen_paare(eintrag: dict) -> list[tuple[float, float]]:
    return [
        (m["value"], m["previous_value"]) for m in eintrag.get("metrics") or []
        if m.get("metric_id") == "gust" and m.get("previous_value") is not None
    ]


def _merker_dateien(uid: str) -> set[str]:
    d = get_data_dir(uid) / "compare_weather_snapshots"
    return {p.name for p in d.iterdir() if "__alarm_" in p.name} if d.is_dir() else set()


def _fixtur_schutz_frisch(daten: dict) -> float:
    frisch = (daten.get("fresh") or {}).get("gust_max_kmh")
    assert isinstance(frisch, (int, float)) and 1 <= frisch < DELTA_ALARM + 1, (
        "Fixtur-Schutz: der Frischwert der Boee muss zwischen 1 und 40 km/h liegen, "
        f"damit AMPEL_BOE + Delta 40 eine Verschaerfung ist; war {frisch!r} ({daten})."
    )
    return float(frisch)


# ═════════════════════════════════ Modul-Schnittstelle ═══════════════════════


def test_modul_bietet_set_weather_anchor_mit_spec_signatur():
    """Spec Source: GIVEN die Spec nennt ``set_weather_anchor(user_id, surface,
    entity_id, location_id, deltas, reset)`` in ``src/services/staging_weather_anchor.py``
    / WHEN das Modul importiert wird / THEN existiert die Funktion mit genau
    diesen Parametern (Route und Validator teilen EINEN Dienst, #1170)."""
    import inspect

    try:
        mod = importlib.import_module("services.staging_weather_anchor")
    except ImportError as exc:
        pytest.fail(f"Spec Source: Modul services.staging_weather_anchor fehlt ({exc}).")
    fn = getattr(mod, "set_weather_anchor", None)
    assert callable(fn), "Spec Source: set_weather_anchor fehlt im Modul."
    namen = list(inspect.signature(fn).parameters)
    assert namen[:6] == ["user_id", "surface", "entity_id", "location_id", "deltas", "reset"], namen


# ═════════════════════════════════ AC-1 ══════════════════════════════════════


@pytest.mark.parametrize("gz_env", [None, "production", "Staging", "staging ", " staging", "STAGING"])
def test_ac1_core_route_ausserhalb_staging_404_und_schreibt_nichts(monkeypatch, gz_env):
    """AC-1 (Core, Produktionslage): GIVEN ``GZ_ENV`` ist nicht exakt
    ``staging`` (fehlend, production, Schreibweisen-Varianten) und ein Nutzer
    mit gueltigem Trip (Etappe heute) / WHEN der Core-Pfad mit gueltigem
    Core-Auth-Header aufgerufen wird / THEN 404 und im Nutzerbaum aendert sich
    keine Datei.

    Heute schon gruen (Route fehlt); nach GREEN bewacht er die Laufzeitsperre
    mit exaktem Vergleich ``== "staging"``."""
    if gz_env is None:
        monkeypatch.delenv("GZ_ENV", raising=False)
    else:
        monkeypatch.setenv("GZ_ENV", gz_env)
    from api.main import app

    uid = _nutzer("ac1prod")
    _lege_trip_an(uid)
    vorher = _stand(uid, mit_diagnose=True)
    antwort = _trip_anker(TestClient(app), uid, "trip-2244")
    assert antwort.status_code == 404, (
        f"AC-1: GZ_ENV={gz_env!r} muss 404 liefern, war {antwort.status_code} {antwort.text[:200]}"
    )
    assert _stand(uid, mit_diagnose=True) == vorher, "AC-1: in Produktionslage wurde geschrieben"


def test_ac1_gegenprobe_staging_liefert_200_und_schreibt_den_anker(client):
    """AC-1 (Gegenprobe): GIVEN ``GZ_ENV=staging`` und derselbe Aufbau /
    WHEN derselbe Aufruf erfolgt / THEN 200 und der datierte Anker des
    heutigen Ortstags liegt vor."""
    uid = _nutzer("ac1stag")
    _lege_trip_an(uid)
    _ok(_trip_anker(client, uid, "trip-2244"), "AC-1")
    anker = get_snapshots_dir(uid) / f"trip-2244_{_heute().isoformat()}.json"
    assert anker.exists(), f"AC-1: datierter Anker {anker.name} fehlt nach 200"


# ═════════════════════════════════ AC-2 ══════════════════════════════════════


def test_ac2_delta_ueber_schwelle_echter_lauf_stellt_alarm_zu_und_protokolliert(client):
    """AC-2: GIVEN ein Trip mit Etappe heute und Delta ``gust_max_kmh`` +40 /
    WHEN der Anker gesetzt und danach der echte Lauf ausgeloest wird / THEN
    wird genau ein Abweichungsalarm zugestellt und im Alarm-Protokoll
    festgehalten, mit dem gesetzten Delta als erkannter Aenderung."""
    uid = _nutzer("ac2")
    _lege_trip_an(uid)
    daten = _ok(_trip_anker(client, uid, "trip-2244"), "AC-2")
    _fixtur_schutz_frisch(daten)

    ergebnis, mails = _trip_lauf(uid)

    assert ergebnis.alerts_sent == 1 and len(mails) == 1, (
        f"AC-2: erwartet genau einen zugestellten Alarm, versandt {ergebnis.alerts_sent}, "
        f"Mails {[s for s, _ in mails]}"
    )
    eintraege = [e for e in read_log(uid)["entries"] if e.get("entity_id") == "trip-2244"]
    assert eintraege and "email" in (eintraege[-1].get("channels_sent") or []), (
        f"AC-2: Alarm-Protokoll ohne zugestellten Eintrag fuer den Trip: {eintraege}"
    )
    paare = _boeen_paare(eintraege[-1])
    assert paare and all(v - p == pytest.approx(DELTA_ALARM) for v, p in paare), (
        f"AC-2: erkannte Aenderung muss das gesetzte Delta {DELTA_ALARM} sein, Protokoll {paare}"
    )


# ═════════════════════════════════ AC-3 ══════════════════════════════════════


def test_ac3_delta_null_kein_alarm_und_grund_no_significant_changes(client, caplog):
    """AC-3: GIVEN derselbe Trip und Delta 0 / WHEN Anker gesetzt und echter
    Lauf / THEN kein Alarm, keine Zustellung, und der Lauf protokolliert den
    Grund ``no_significant_changes`` fuer diesen Trip (Lauf-Log des Detektors,
    ``trip_alert`` "No changes for trip ...")."""
    uid = _nutzer("ac3")
    _lege_trip_an(uid)
    daten = _ok(_trip_anker(client, uid, "trip-2244", delta=0), "AC-3")
    assert daten["anchor"]["gust_max_kmh"] == pytest.approx(daten["fresh"]["gust_max_kmh"]), daten

    with caplog.at_level(logging.DEBUG):
        ergebnis, mails = _trip_lauf(uid)

    assert ergebnis.alerts_sent == 0 and not mails, (
        f"AC-3: Delta 0 darf keinen Alarm ausloesen, Mails {[s for s, _ in mails]}"
    )
    gruende = [r.getMessage() for r in caplog.records if "trip-2244" in r.getMessage()]
    assert any("no_significant_changes" in m for m in gruende), (
        f"AC-3: Grund no_significant_changes fehlt im Lauf-Protokoll: {gruende}"
    )
    assert not [e for e in read_log(uid)["entries"] if e.get("channels_sent")], (
        "AC-3: Alarm-Protokoll darf keine Zustellung enthalten"
    )


# ═════════════════════════════════ AC-4 ══════════════════════════════════════


def test_ac4_vergleich_alarm_genau_fuer_ort_x(client):
    """AC-4: GIVEN ein Preset mit drei Orten, Anker mit Delta 0 fuer zwei Orte
    und Delta +40 nur fuer Ort X (Stubai) / WHEN der echte Compare-Lauf
    ausgeloest wird / THEN entsteht ein Alarm genau fuer Ort X; nur X bekommt
    den Kanal-Merker der Zustellung, die uebrigen Orte loesen nichts aus."""
    uid = _nutzer("ac4")
    _lege_vergleich_an(uid)
    for loc_id, *_ in (ORT_I, ORT_Z):
        _ok(_vergleich_anker(client, uid, "cp-2244", loc_id, delta=0), "AC-4")
    daten = _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "AC-4")
    _fixtur_schutz_frisch(daten)

    sent, mails = _vergleich_lauf(uid)

    assert sent == 1 and len(mails) == 1, f"AC-4: erwartet ein Alarm-Versand, war {sent}/{len(mails)}"
    eintrag = [e for e in read_log(uid)["entries"] if e.get("entity_id") == "cp-2244"][-1]
    assert (eintrag.get("measurement_point") or {}).get("location_id") == ORT_S[0], (
        f"AC-4: Alarm muss genau Ort {ORT_S[0]} betreffen, Protokoll {eintrag}"
    )
    assert _merker_dateien(uid) == {f"cp-2244__{ORT_S[0]}__alarm_email.json"}, (
        f"AC-4: nur Ort X darf einen Zustell-Merker bekommen, Merker {_merker_dateien(uid)}"
    )
    paare = _boeen_paare(eintrag)
    assert paare and all(v - p == pytest.approx(DELTA_ALARM) for v, p in paare), paare


# ═════════════════════════════════ AC-5 ══════════════════════════════════════


def _nutzer_b_mit_allem(uid_b: str) -> None:
    """B mit eigenem Trip, Preset, Snapshots, alert_state, Throttle-Eintrag und
    Tageszaehler -- alles ueber die echten Dienste geschrieben."""
    from services import alert_daily_limit
    from services.alert_state import AlertStateService
    from services.throttle_store import ThrottleStore
    from tests.tdd._compare_channel_anchor_fixtures import punkt
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from tests.helpers.alert_log_fixtures import weather
    from services.weather_snapshot import WeatherSnapshotService

    _lege_trip_an(uid_b, "trip-b-2244")
    _lege_vergleich_an(uid_b, "cp-b-2244")
    WeatherSnapshotService(user_id=uid_b).save_dated(
        "trip-b-2244", _heute(), [weather(1, gust_max_kmh=11.0)],
    )
    CompareWeatherSnapshotService(user_id=uid_b).save("cp-b-2244", ORT_S[0], punkt(ORT_S[0], 3.0))
    jetzt = datetime.now(timezone.utc)
    state = AlertStateService(user_id=uid_b)
    state.save("trip-b-2244", {"gust_max_kmh:1": {"last_reported_value": 12.0}})
    ThrottleStore(uid_b).record("trip", "trip-b-2244", jetzt)
    alert_daily_limit.increment(uid_b, jetzt, TRIP_ZONE)


def test_ac5_fremde_und_unbekannte_ids_404_und_b_bleibt_byte_identisch(client):
    """AC-5 (Mandantentrennung): GIVEN Nutzer A und B, B mit eigenem Trip,
    Preset, Snapshots, alert_state, Throttle und Tageszaehler / WHEN A die
    Trip- bzw. Preset-ID von B oder eine unbekannte ID sendet / THEN 404 und
    keine Datei bei B aendert sich."""
    uid_a, uid_b = _nutzer("ac5a"), _nutzer("ac5b")
    _lege_trip_an(uid_a, "trip-a-2244")
    _nutzer_b_mit_allem(uid_b)
    b_vorher = _stand(uid_b, mit_diagnose=True)
    assert {"alert_daily_count.json", "throttle_state.json"} <= set(b_vorher), (
        f"Fixtur-Schutz: B braucht Throttle und Tageszaehler, hat {sorted(b_vorher)}"
    )

    # Positivkontrolle: ohne sie bewiese "404" nur, dass die Route fehlt.
    _ok(_trip_anker(client, uid_a, "trip-a-2244"), "AC-5 Positivkontrolle")
    b_vorher = _stand(uid_b, mit_diagnose=True)
    faelle = [
        _trip_anker(client, uid_a, "trip-b-2244"),
        _trip_anker(client, uid_a, "trip-gibt-es-nicht"),
        _vergleich_anker(client, uid_a, "cp-b-2244", ORT_S[0]),
        _vergleich_anker(client, uid_a, "cp-gibt-es-nicht", ORT_S[0]),
    ]
    for antwort in faelle:
        assert antwort.status_code == 404, (
            f"AC-5: fremde/unbekannte ID muss 404 liefern, war {antwort.status_code} {antwort.text[:200]}"
        )
    assert _stand(uid_b, mit_diagnose=True) == b_vorher, "AC-5 Datenleck: Dateien von B veraendert"


def test_ac5_gueltiger_eigener_aufruf_mit_fremden_nutzerfeldern_laesst_b_unberuehrt(client):
    """AC-5: GIVEN A und B wie oben / WHEN A einen gueltigen Aufruf fuer den
    EIGENEN Trip macht, mit ``user_id``/``username`` von B im Body / THEN
    200, der Anker liegt bei A, bei B bleiben Snapshots, alert_state, Throttle
    und Tageszaehler byte-identisch, und es entsteht kein Verzeichnis
    ``default``."""
    uid_a, uid_b = _nutzer("ac5c"), _nutzer("ac5d")
    _lege_trip_an(uid_a, "trip-a-2244")
    _nutzer_b_mit_allem(uid_b)
    b_vorher = _stand(uid_b, mit_diagnose=True)
    default_dir = get_data_root() / "users" / "default"
    default_vorher = default_dir.exists()

    antwort = _trip_anker(client, uid_a, "trip-a-2244", user_id=uid_b, username=uid_b)

    _ok(antwort, "AC-5")
    assert (get_snapshots_dir(uid_a) / f"trip-a-2244_{_heute().isoformat()}.json").exists(), (
        "AC-5: der Anker gehoert zu A (user_id aus dem Auth-Kontext)"
    )
    assert _stand(uid_b, mit_diagnose=True) == b_vorher, "AC-5 Datenleck: Dateien von B veraendert"
    if not default_vorher:
        assert not default_dir.exists(), "AC-5: Verzeichnis users/default darf nicht entstehen"


# ═════════════════════════════════ AC-6 ══════════════════════════════════════


@pytest.mark.parametrize("fall", ["nur_morgen", "abgelaufen"])
def test_ac6_trip_ohne_etappe_heute_409_und_nichts_geschrieben(client, fall):
    """AC-6: GIVEN ein Trip, dessen Etappen nur morgen liegen, bzw. ein bereits
    abgelaufener Trip / WHEN der Anker gesetzt werden soll / THEN 409
    ``trip_not_active_today``, keine Datei geschrieben, Trip-Datei unveraendert."""
    uid = _nutzer(f"ac6{fall[:4]}")
    heute = _heute()
    tage = ([heute + timedelta(days=1), heute + timedelta(days=2)] if fall == "nur_morgen"
            else [heute - timedelta(days=3), heute - timedelta(days=2)])
    _lege_trip_an(uid, tage=tage)
    vorher = _stand(uid)

    antwort = _trip_anker(client, uid, "trip-2244")

    _fehler(antwort, 409, "trip_not_active_today", f"AC-6 ({fall})")
    assert _stand(uid) == vorher, f"AC-6 ({fall}): Dateien veraendert (Anker oder Trip)"


# ═════════════════════════════════ AC-7 ══════════════════════════════════════


def _zustand(uid: str, trip_id: str) -> dict[str, str]:
    d = get_data_dir(uid)
    namen = ("throttle_state.json", "alert_daily_count.json", f"alert_state/{trip_id}.json")
    return {n: (d / n).read_text() if (d / n).exists() else "<fehlt>" for n in namen}


def test_ac7_reset_default_zweiter_lauf_alarmiert_erneut(client):
    """AC-7 (reset=true, Default): GIVEN ein Trip mit 120 min Sperrzeit, bei
    dem nach einem ersten Anker-und-Lauf-Durchgang Cooldown, Melde-Gedaechtnis
    und Tageszaehler wirken / WHEN direkt danach erneut Anker gesetzt (ohne
    ``reset``-Angabe) und der Lauf ausgeloest wird / THEN alarmiert der zweite
    Lauf erneut, und die Antwort meldet alle drei Resets."""
    uid = _nutzer("ac7an")
    _lege_trip_an(uid, cooldown=120)
    _ok(_trip_anker(client, uid, "trip-2244"), "AC-7")
    erst, mails1 = _trip_lauf(uid)
    assert erst.alerts_sent == 1, "Fixtur-Schutz: der erste Durchgang muss alarmieren"
    belegt = _zustand(uid, "trip-2244")
    assert "<fehlt>" not in belegt.values(), f"Fixtur-Schutz: Zustand nach Lauf 1 unvollstaendig {belegt}"

    daten = _ok(_trip_anker(client, uid, "trip-2244"), "AC-7")
    zweit, mails2 = _trip_lauf(uid)

    assert daten.get("reset") == {"throttle": True, "alert_state": True, "daily_count": True}, (
        f"AC-7: Antwort muss alle drei Resets melden, war {daten.get('reset')}"
    )
    assert zweit.alerts_sent == 1 and len(mails2) == 1, (
        f"AC-7: nach Reset muss der zweite Lauf erneut alarmieren, versandt {zweit.alerts_sent}"
    )


def test_ac7_reset_false_laesst_zustand_stehen_und_unterdrueckt(client):
    """AC-7 (reset=false): GIVEN derselbe Aufbau nach einem ersten Alarm /
    WHEN der Anker mit ``reset=false`` erneut gesetzt und gelaufen wird / THEN
    bleiben Throttle, alert_state und Tageszaehler unveraendert, die Antwort
    meldet keinen Reset, und der zweite Lauf wird unterdrueckt."""
    uid = _nutzer("ac7aus")
    _lege_trip_an(uid, cooldown=120)
    _ok(_trip_anker(client, uid, "trip-2244"), "AC-7")
    erst, _ = _trip_lauf(uid)
    assert erst.alerts_sent == 1, "Fixtur-Schutz: der erste Durchgang muss alarmieren"
    vorher = _zustand(uid, "trip-2244")

    daten = _ok(_trip_anker(client, uid, "trip-2244", reset=False), "AC-7")

    assert _zustand(uid, "trip-2244") == vorher, "AC-7: reset=false darf keinen Zustand anfassen"
    assert daten.get("reset") == {"throttle": False, "alert_state": False, "daily_count": False}, (
        f"AC-7: reset=false muss drei false melden, war {daten.get('reset')}"
    )
    zweit, mails2 = _trip_lauf(uid)
    assert zweit.alerts_sent == 0 and not mails2, (
        f"AC-7: ohne Reset muss der zweite Lauf unterdrueckt sein, Mails {[s for s, _ in mails2]}"
    )


# ═════════════════════════════════ AC-8 ══════════════════════════════════════


def _uhr(zone: ZoneInfo, stunden: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=stunden)).astimezone(zone).strftime("%H:%M")


def _pruefe_antwort_form(daten: dict, delta: float, ac: str) -> None:
    for feld in ("surface", "entity_id", "target_date", "fresh", "anchor", "reset", "warnings"):
        assert feld in daten, f"{ac}: Antwortfeld {feld!r} fehlt: {daten}"
    date.fromisoformat(daten["target_date"])
    frisch, anker = daten["fresh"]["gust_max_kmh"], daten["anchor"]["gust_max_kmh"]
    assert anker == pytest.approx(frisch - delta), (
        f"{ac}: anchor muss fresh - Delta sein ({frisch} - {delta}), war {anker}"
    )


def test_ac8_ohne_gate_warnings_leer_und_anchor_gleich_fresh_minus_delta(client):
    """AC-8 (Gegenprobe): GIVEN ein gueltiger Trip ohne aktives Gate / WHEN
    die Antwort gelesen wird / THEN ``warnings`` ist leer und die Antwort
    traegt ``target_date`` (heutiger Ortstag), ``fresh`` und ``anchor`` je
    Delta-Feld mit anchor = fresh - Delta (auch fuer ein negatives Delta)."""
    uid = _nutzer("ac8leer")
    _lege_trip_an(uid)
    for delta in (DELTA_ALARM, -12.5):
        daten = _ok(_trip_anker(client, uid, "trip-2244", delta=delta), "AC-8")
        _pruefe_antwort_form(daten, delta, "AC-8")
        assert daten["warnings"] == [], f"AC-8: ohne Gate keine Warnung, war {daten['warnings']}"
        assert daten["target_date"] == _heute().isoformat(), daten["target_date"]
        assert daten["surface"] == "trip" and daten["entity_id"] == "trip-2244", daten


@pytest.mark.parametrize("gate", ["quiet_hours_active", "briefing_due", "trip_paused"])
def test_ac8_trip_gate_wird_als_warnung_gemeldet(client, gate):
    """AC-8 (Trip): GIVEN aktive Ruhezeit / anstehendes Briefing (Morgen-Slot
    in der naechsten Ortsstunde) / pausierter Trip / WHEN der Anker gesetzt
    wird / THEN 200 und ``warnings`` enthaelt genau die zutreffende Kennung,
    dazu target_date, fresh und anchor."""
    from datetime import time as dtime

    uid = _nutzer(f"ac8{gate[:5]}")
    trip = _trip("trip-2244", [_heute(), _heute() + timedelta(days=1)])
    if gate == "quiet_hours_active":
        trip.alert_quiet_from, trip.alert_quiet_to = _uhr(TRIP_ZONE, -1), _uhr(TRIP_ZONE, 1)
    elif gate == "briefing_due":
        stunde = (datetime.now(timezone.utc) + timedelta(hours=1)).astimezone(TRIP_ZONE).hour
        trip.report_config.morning_time = dtime(stunde, 0)
    else:
        trip.paused_at = datetime.now(timezone.utc).isoformat()
    save_trip(trip, user_id=uid)

    daten = _ok(_trip_anker(client, uid, "trip-2244"), f"AC-8 ({gate})")

    _pruefe_antwort_form(daten, DELTA_ALARM, f"AC-8 ({gate})")
    assert gate in daten["warnings"], f"AC-8: Warnung {gate} fehlt, war {daten['warnings']}"
    assert set(daten["warnings"]) <= WARNUNGEN, daten["warnings"]


def test_ac8_stummes_preset_wird_als_warnung_gemeldet(client):
    """AC-8 (Vergleich): GIVEN ein pausiertes (stummes) Preset / WHEN der
    Anker fuer einen Ort gesetzt wird / THEN 200 mit ``preset_muted`` in
    ``warnings``; ohne Pause (Gegenprobe) ist ``warnings`` leer."""
    uid = _nutzer("ac8stumm")
    _lege_vergleich_an(uid, paused_at=datetime.now(timezone.utc).isoformat())
    daten = _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "AC-8")
    _pruefe_antwort_form(daten, DELTA_ALARM, "AC-8")
    assert "preset_muted" in daten["warnings"], daten["warnings"]

    uid2 = _nutzer("ac8laut")
    _lege_vergleich_an(uid2)
    daten2 = _ok(_vergleich_anker(client, uid2, "cp-2244", ORT_S[0]), "AC-8")
    assert daten2["warnings"] == [], f"AC-8 Gegenprobe: ohne Gate keine Warnung, war {daten2['warnings']}"
    assert daten2["surface"] == "compare" and daten2["entity_id"] == "cp-2244", daten2


# ═════════════════════════════════ AC-9 ══════════════════════════════════════


def test_ac9_trip_lesepfad_liefert_gesetzten_anker_und_kanal_anker_sind_weg(client):
    """AC-9 (Trip): GIVEN rollierende Kanal-Anker (E-Mail, Telegram) des Trips
    mit einem anderen Boeenwert / WHEN der Endpunkt den Anker setzt und der
    Produktions-Lesepfad ``_get_cached_weather(tagesgleicher_anker_noetig=True)``
    liest / THEN liefert er je Segment frisch - Delta (nicht den alten
    Kanal-Anker), und die Kanal-Anker-Dateien des Trips sind entfernt."""
    from services.trip_alert import TripAlertService
    from services.weather_snapshot import WeatherSnapshotService
    from tests.helpers.alert_log_fixtures import weather

    uid = _nutzer("ac9trip")
    trip = _lege_trip_an(uid)
    snap = WeatherSnapshotService(user_id=uid)
    for kanal in ("email", "telegram"):
        snap.save_alarm_anchor("trip-2244", _heute(), [weather(1, gust_max_kmh=77.0)], kanal)
    kanal_dateien = sorted(get_snapshots_dir(uid).glob("trip-2244_alarm_anchor_*.json"))
    assert len(kanal_dateien) == 2, f"Fixtur-Schutz: Kanal-Anker fehlen {kanal_dateien}"

    daten = _ok(_trip_anker(client, uid, "trip-2244"), "AC-9")
    gelesen = TripAlertService(settings=settings_email_only(), user_id=uid)._get_cached_weather(
        trip, tagesgleicher_anker_noetig=True,
    )

    assert gelesen, "AC-9: der Lesepfad liefert keinen Anker"
    werte = [s.aggregated.gust_max_kmh for s in gelesen]
    erwartet = [f - DELTA_ALARM for f in _frisch_je_segment(uid, gelesen)]
    assert werte == pytest.approx(erwartet), f"AC-9: Lesepfad {werte}, erwartet frisch-Delta {erwartet}"
    assert daten["anchor"]["gust_max_kmh"] in werte, (daten["anchor"], werte)
    assert not list(get_snapshots_dir(uid).glob("trip-2244_alarm_anchor*.json")), (
        "AC-9: rollierende Kanal-Anker des Trips muessen entfernt sein"
    )


def test_ac9_vergleich_lesepfad_liefert_gesetzten_anker_und_nur_merker_des_orts_sind_weg(client):
    """AC-9 (Vergleich): GIVEN Kanal-Merker fuer Ort X und Ort Y mit anderem
    Wert / WHEN der Endpunkt den Anker fuer Ort X setzt und
    ``resolve_compare_anchor`` liest / THEN ist die Basis von X der gesetzte
    Anker (fresh - Delta, frisch gestempelt, mit target_date), die Merker von X
    sind entfernt, die von Y bleiben."""
    from services.compare_alert import resolve_compare_anchor
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from tests.tdd._compare_channel_anchor_fixtures import kanal_merker

    uid = _nutzer("ac9cmp")
    _lege_vergleich_an(uid)
    for loc in (ORT_S[0], ORT_Z[0]):
        for kanal in ("email", "telegram"):
            kanal_merker(uid, "cp-2244", loc, kanal, 99.0, alter=timedelta(hours=1))

    daten = _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "AC-9")
    basis, _ = resolve_compare_anchor(
        CompareWeatherSnapshotService(user_id=uid), "cp-2244", ORT_S[0], {"email", "telegram"},
    )

    assert basis, "AC-9: resolve_compare_anchor liefert keine Basis"
    assert basis[0].aggregated.gust_max_kmh == pytest.approx(daten["anchor"]["gust_max_kmh"]), (
        basis[0].aggregated, daten["anchor"],
    )
    assert daten["anchor"]["gust_max_kmh"] == pytest.approx(daten["fresh"]["gust_max_kmh"] - DELTA_ALARM)
    assert basis[0].target_date is not None and basis[0].target_date.isoformat() == daten["target_date"], (
        f"AC-9: Briefing-Anker muss den Ortstag tragen, war {basis[0].target_date}"
    )
    assert datetime.now(timezone.utc) - basis[0].fetched_at.astimezone(timezone.utc) < timedelta(minutes=5)
    assert _merker_dateien(uid) == {
        f"cp-2244__{ORT_Z[0]}__alarm_email.json", f"cp-2244__{ORT_Z[0]}__alarm_telegram.json",
    }, f"AC-9: nur die Merker von Ort X entfernen, uebrig {_merker_dateien(uid)}"


# ═════════════════════════════════ AC-11 ═════════════════════════════════════


_FEHLFAELLE = [
    ("unbekannte_metrik", {"surface": "trip", "entity_id": "trip-2244",
                           "deltas": {"gibt_es_nicht": 5}}, "unknown_metric"),
    ("zeitpunkt_feld", {"surface": "trip", "entity_id": "trip-2244",
                        "deltas": {"thunder_onset_utc": 1}}, "unknown_metric"),
    ("text_delta", {"surface": "trip", "entity_id": "trip-2244",
                    "deltas": {"gust_max_kmh": "viel"}}, "invalid_delta"),
    ("bool_delta", {"surface": "trip", "entity_id": "trip-2244",
                    "deltas": {"gust_max_kmh": True}}, "invalid_delta"),
    ("null_delta", {"surface": "trip", "entity_id": "trip-2244",
                    "deltas": {"gust_max_kmh": None}}, "invalid_delta"),
    ("unbekanntes_surface", {"surface": "radar", "entity_id": "trip-2244",
                             "deltas": {"gust_max_kmh": 5}}, "invalid_surface"),
    ("compare_ohne_ort", {"surface": "compare", "entity_id": "cp-2244",
                          "deltas": {"gust_max_kmh": 5}}, "location_id_required"),
    ("gemischt_gueltig_und_unbekannt", {"surface": "trip", "entity_id": "trip-2244",
                                        "deltas": {"gust_max_kmh": 5, "gibt_es_nicht": 1}},
     "unknown_metric"),
]


@pytest.mark.parametrize("name,body,kennung", _FEHLFAELLE, ids=[f[0] for f in _FEHLFAELLE])
def test_ac11_fehlfaelle_400_mit_kennung_und_nichts_geschrieben(client, name, body, kennung):
    """AC-11: GIVEN ein gueltiger Staging-Aufruf mit Trip (Etappe heute),
    Preset und vorhandenem Zustand (Throttle, Tageszaehler, alert_state) /
    WHEN eine unbekannte Metrik, ein Zeitpunkt-Feld, ein nicht-numerisches
    Delta, ein unbekanntes ``surface`` oder bei compare keine ``location_id``
    gesendet wird / THEN 400 mit der Fehlerkennung und kein Anker, kein
    Zustand geschrieben."""
    from services import alert_daily_limit
    from services.alert_state import AlertStateService
    from services.throttle_store import ThrottleStore

    uid = _nutzer("ac11")
    _lege_trip_an(uid)
    _lege_vergleich_an(uid)
    jetzt = datetime.now(timezone.utc)
    ThrottleStore(uid).record("trip", "trip-2244", jetzt)
    alert_daily_limit.increment(uid, jetzt, TRIP_ZONE)
    AlertStateService(user_id=uid).save("trip-2244", {"gust_max_kmh:1": {"last_reported_value": 5.0}})
    vorher = _stand(uid)

    antwort = client.post(PFAD, params={"user_id": uid}, json=body)

    _fehler(antwort, 400, kennung, f"AC-11 ({name})")
    assert _stand(uid) == vorher, f"AC-11 ({name}): es wurde geschrieben"


def test_ac11_nicht_endliches_delta_wird_abgelehnt(client):
    """AC-11: GIVEN ein Delta, das als JSON-Zahl ueber jeden endlichen Wert
    hinausgeht (1e400 -> inf beim Parsen) / WHEN gesendet / THEN 400
    ``invalid_delta``, nichts geschrieben."""
    uid = _nutzer("ac11inf")
    _lege_trip_an(uid)
    vorher = _stand(uid)
    antwort = client.post(
        PFAD, params={"user_id": uid},
        content=b'{"surface":"trip","entity_id":"trip-2244","deltas":{"gust_max_kmh":1e400}}',
        headers={"Content-Type": "application/json"},
    )
    _fehler(antwort, 400, "invalid_delta", "AC-11 (inf)")
    assert _stand(uid) == vorher, "AC-11 (inf): es wurde geschrieben"


@pytest.mark.parametrize("delta", [0, -15.5, 3])
def test_ac11_grenzfaelle_null_negativ_ganzzahl_liefern_200(client, delta):
    """AC-11 (gueltige Grenzfaelle): GIVEN Delta 0, ein negatives Delta bzw.
    eine Ganzzahl / WHEN gesendet / THEN 200 mit anchor = fresh - Delta."""
    uid = _nutzer("ac11ok")
    _lege_trip_an(uid)
    daten = _ok(_trip_anker(client, uid, "trip-2244", delta=delta), "AC-11")
    _pruefe_antwort_form(daten, float(delta), "AC-11")


# ═════════════════════ Fix-Loop 1 (Adversary F002, F003, F005) ═══════════════


def test_ac5_f002_eigener_ort_ausserhalb_des_vergleichs_404_und_nichts_geschrieben(client):
    """AC-5 / F002: GIVEN Nutzer A mit Vergleich ``cp-2244`` (Orte I, S, Z) und
    einem EIGENEN weiteren Ort X, der NICHT im Vergleich liegt / WHEN A den
    Anker fuer Vergleich ``cp-2244`` und Ort X setzen will / THEN 404
    ``vergleich_orte_fremd`` und keine Datei aendert sich (kein Anker fuer
    einen Ort, den der Vergleich gar nicht beobachtet). Positivkontrolle: ein
    Ort des Vergleichs liefert 200."""
    uid = _nutzer("f002")
    _lege_vergleich_an(uid)
    ort_x = ("loc-2244-x", "Achensee", 47.4500, 11.7100)
    save_location(SavedLocation(id=ort_x[0], name=ort_x[1], lat=ort_x[2], lon=ort_x[3],
                                elevation_m=930), user_id=uid)
    vorher = _stand(uid)

    antwort = _vergleich_anker(client, uid, "cp-2244", ort_x[0])

    _fehler(antwort, 404, "vergleich_orte_fremd", "AC-5 / F002")
    assert _stand(uid) == vorher, "AC-5 / F002: fuer einen Ort ausserhalb des Vergleichs wurde geschrieben"
    _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "AC-5 / F002 Positivkontrolle")


def test_ac8_f003_vergleich_ruhezeit_wird_als_warnung_gemeldet(client):
    """AC-8 / F003 (Vergleich): GIVEN ein Preset, dessen Ruhezeit gerade laeuft
    (Ortszeit der Vergleichsorte) / WHEN der Anker fuer einen Ort gesetzt wird
    / THEN 200 mit ``quiet_hours_active`` in ``warnings`` (Gate gemeldet, nicht
    umgangen); die Gegenprobe ohne Ruhezeit steht in
    ``test_ac8_stummes_preset_wird_als_warnung_gemeldet``."""
    uid = _nutzer("f003")
    _lege_vergleich_an(uid, alert_quiet_from=_uhr(VERGLEICH_ZONE, -1),
                       alert_quiet_to=_uhr(VERGLEICH_ZONE, 1))

    daten = _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "AC-8 / F003")

    _pruefe_antwort_form(daten, DELTA_ALARM, "AC-8 / F003")
    assert "quiet_hours_active" in daten["warnings"], (
        f"AC-8 / F003: Ruhezeit des Vergleichs fehlt in warnings, war {daten['warnings']}"
    )
    assert set(daten["warnings"]) <= WARNUNGEN, daten["warnings"]


def test_f005_dienst_lehnt_user_default_ab_und_schreibt_nichts():
    """F005 (Mandantentrennung, Dienst-Ebene): GIVEN unter ``default`` liegt ein
    gueltiger Trip mit Etappe heute (genau der Fall, in dem ein stiller
    Rueckfall SCHREIBEN wuerde) / WHEN ``set_weather_anchor`` mit
    ``user_id="default"`` gerufen wird / THEN ``ValueError`` (keine
    Fachantwort wie 404) und keine Datei unter ``default`` aendert sich."""
    from services.staging_weather_anchor import AnkerFehler, set_weather_anchor

    _lege_trip_an("default")
    vorher = _stand("default", mit_diagnose=True)
    assert vorher, "Fixtur-Schutz: der Trip unter default muss existieren"

    with pytest.raises(ValueError) as fehler:
        set_weather_anchor("default", "trip", "trip-2244", None, {"gust_max_kmh": DELTA_ALARM})

    assert not isinstance(fehler.value, AnkerFehler), fehler.value
    assert _stand("default", mit_diagnose=True) == vorher, "F005: unter default wurde geschrieben"


@pytest.mark.parametrize("delta", [10, 2, -10])
def test_f005_gewitterstufe_bleibt_bei_grossem_delta_auf_der_skala(client, delta):
    """F005 (Gewitterstufe): GIVEN ein Trip mit Etappe heute / WHEN ein Delta
    auf ``thunder_level_max`` die Ordinalskala NONE=0..HIGH=3 verlassen wuerde
    (frisch - Delta < 0 bzw. > 3) / THEN 200, der Anker liegt auf der Skala
    (auf 0 bzw. 3 begrenzt), und der Produktions-Lesepfad liefert genau diese
    Stufe (kein Ringschluss ueber negative Listenindizes)."""
    from app.models import ThunderLevel
    from services.trip_alert import TripAlertService

    uid = _nutzer("f005t")
    trip = _lege_trip_an(uid)
    daten = _ok(_setze(client, uid, surface="trip", entity_id="trip-2244",
                       deltas={"thunder_level_max": delta}), "F005")
    frisch, anker = daten["fresh"]["thunder_level_max"], daten["anchor"]["thunder_level_max"]
    assert isinstance(frisch, (int, float)), f"Fixtur-Schutz: Frischwert der Gewitterstufe fehlt ({daten})"

    erwartet = min(max(frisch - delta, 0), 3)
    assert anker == erwartet, f"F005: Anker {anker}, erwartet auf 0..3 begrenzt {erwartet} (frisch {frisch})"
    gelesen = TripAlertService(settings=settings_email_only(), user_id=uid)._get_cached_weather(
        trip, tagesgleicher_anker_noetig=True,
    )
    stufen = list(ThunderLevel)
    assert gelesen and all(
        s.aggregated.thunder_level_max is not None
        and stufen.index(ThunderLevel(s.aggregated.thunder_level_max)) in (0, 1, 2, 3)
        for s in gelesen
    ), [s.aggregated.thunder_level_max for s in gelesen or []]
    assert stufen.index(ThunderLevel(gelesen[0].aggregated.thunder_level_max)) == erwartet


def test_ac9_f005_vergleichsanker_ist_frisch_gestempelt_auch_bei_cache_treffer(client):
    """AC-9 / F005 (``fetched_at``): GIVEN der geteilte Wetter-Cache haelt fuer
    den Ort einen Eintrag, der vor 8 Minuten geholt wurde (noch im
    10-Minuten-TTL, der Abruf ist ein Cache-Treffer mit altem Zeitstempel) /
    WHEN der Anker gesetzt wird / THEN liefert der Produktions-Lesepfad
    ``resolve_compare_anchor`` einen Anker, der zum Zeitpunkt des Setzens
    gestempelt ist -- nicht mit dem Alter des Cache-Eintrags."""
    from services.compare_alert import resolve_compare_anchor
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.weather_cache import get_shared_weather_cache

    uid = _nutzer("f005f")
    _lege_vergleich_an(uid)
    _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "F005 Cache fuellen")
    eintraege = list(get_shared_weather_cache()._cache.values())
    assert eintraege, "Fixtur-Schutz: der erste Abruf muss den geteilten Cache fuellen"
    for eintrag in eintraege:
        eintrag.cached_at -= timedelta(minutes=8)

    vor_dem_setzen = datetime.now(timezone.utc)
    _ok(_vergleich_anker(client, uid, "cp-2244", ORT_S[0]), "F005")
    basis, _ = resolve_compare_anchor(
        CompareWeatherSnapshotService(user_id=uid), "cp-2244", ORT_S[0], {"email"},
    )

    assert basis, "F005: resolve_compare_anchor liefert keine Basis"
    gestempelt = basis[0].fetched_at.astimezone(timezone.utc)
    assert gestempelt >= vor_dem_setzen - timedelta(seconds=1), (
        f"F005: Anker traegt {gestempelt}, gesetzt wurde ab {vor_dem_setzen} -- "
        "der Zeitstempel des Cache-Eintrags darf nicht durchschlagen"
    )


# ═══════════ Issue #3944: Grenzen, die der Alarm aus der Stundenreihe liest ═══════════


def _mit_nullgradgrenze(monkeypatch, wert: float) -> None:
    """Die Fixture-Reihen tragen keine Nullgradgrenze: jede Stunde bekommt
    ``wert`` am Provider-Ausgang; Aggregation, Anker und Lauf bleiben echt."""
    from providers.fixture import FixtureProvider

    original = FixtureProvider.fetch_forecast

    def fetch(self, *args, **kwargs):
        reihe = original(self, *args, **kwargs)
        for punkt in reihe.data:
            punkt.freezing_level_m = wert
        return reihe

    monkeypatch.setattr(FixtureProvider, "fetch_forecast", fetch)


def _nullgrad_auswahl(uid: str, trip: Trip) -> None:
    trip.display_config.metrics = [MetricConfig(metric_id="freezing_level", enabled=True)]
    trip.display_config.metric_alert_levels = None
    trip.display_config.ampel = {"template": "alpen-trekking"}
    save_trip(trip, user_id=uid)


@pytest.mark.parametrize("delta, alarme", [(-300, 1), (0, 0)])
def test_3944_trip_delta_nullgradgrenze_loest_echten_alarm_aus(client, monkeypatch, delta, alarme):
    """GIVEN hoechste Stelle 300 m und Nullgradgrenze 150 m (orange) / WHEN der
    Anker 300 m hoeher liegt (450 m, gelb) / THEN genau ein Alarm; Delta 0 keiner."""
    _mit_nullgradgrenze(monkeypatch, 150.0)
    uid = _nutzer("3944t")
    _nullgrad_auswahl(uid, _lege_trip_an(uid))
    _ok(_setze(client, uid, surface="trip", entity_id="trip-2244",
               deltas={"freezing_level_m": delta}), "#3944")

    ergebnis, mails = _trip_lauf(uid)

    assert (ergebnis.alerts_sent, len(mails)) == (alarme, alarme), [s for s, _ in mails]


def test_3944_vergleich_delta_nullgradgrenze_alarmiert_nur_den_verschobenen_ort(client, monkeypatch):
    """GIVEN zwei Orte auf 800 m, Nullgradgrenze 650 m (orange) / WHEN nur der
    Anker von Stubai 300 m hoeher liegt / THEN genau ein Alarm fuer Stubai."""
    _mit_nullgradgrenze(monkeypatch, 650.0)
    uid = _nutzer("3944v")
    _lege_vergleich_an(uid, orte=(ORT_I, ORT_S), display_config={
        "active_metrics": [{"metric_id": "freezing_level", "aggregation": "min"}],
        "ampel": {"template": "alpen-trekking"}})
    for loc_id, delta in ((ORT_I[0], 0), (ORT_S[0], -300)):
        _ok(_setze(client, uid, surface="compare", entity_id="cp-2244", location_id=loc_id,
                   deltas={"freezing_level_m": delta}), "#3944")

    sent, mails = _vergleich_lauf(uid)

    assert (sent, len(mails)) == (1, 1), [s for s, _ in mails]
    assert _merker_dateien(uid) == {f"cp-2244__{ORT_S[0]}__alarm_email.json"}
