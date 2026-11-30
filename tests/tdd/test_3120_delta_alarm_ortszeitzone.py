"""TDD RED — Issue #3120: Δ-Alarm des Ortsvergleichs zeigt die Orts-Zeitzone.

Spec: docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md (AC-1 bis AC-6).

Der Abweichungs-Alarm (Δ) des Ortsvergleichs leitet seine Uhrzeiten aus den
Koordinaten ab und ignoriert `SavedLocation.timezone`. Radar- und amtliche
Alarme nutzen den einen Aufloeser `resolve_location_tz`; der Δ-Alarm soll
dieselbe Ortszeit zeigen.

Aus Nutzersicht gemessen: die tatsaechlich zugestellten Kanaltexte (Aufzeichner
der vier Ausgaenge, `tests/helpers/transport_mitschrift.py`) bzw. die
Vorschau-Kanaltexte. Kein Mock-Theater, kein Aufruf des neuen `tz`-Parameters:
alle Tests laufen ueber die oeffentlichen Pfade (`CompareAlertService`,
`render_compare_alert_preview`, `AlertTestService`).

Zeit: Der Ort liegt bei Wien (48.21/16.37, Europe/Vienna), die Orts-Zeitzone ist
America/New_York (Unterschied 5-6 h). "Stand" haengt an `now()`, "Vergleichsbasis"
an einem festen Anker (jetzt - 2 h). Erwartet werden die HH:MM-Texte, die der
Projekt-Formatierer `utils.timezone.local_fmt` in der jeweiligen Zone bildet;
"Stand" wird gegen die Minuten vor und nach dem Lauf geprueft (Minutenwechsel).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.loader import get_data_dir, save_location
from app.models import SegmentWeatherSummary
from app.user import SavedLocation
from utils.timezone import local_fmt

from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.transport_mitschrift import aufzeichner_installieren
from tests.helpers.vorschau_umgebung import env  # noqa: F401  (Fixture)
from tests.tdd._compare_kette_fixtures import settings_fuer, transport_einrichten
from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

LAT, LON = 48.21, 16.37  # Wien
VIE = ZoneInfo("Europe/Vienna")
NYC = ZoneInfo("America/New_York")
LOC_ID = "loc-3120"
ANKER_ALTER = timedelta(hours=2)
KANAELE = ("email", "sms", "premium_sms", "telegram")


# ---------------------------------------------------------------------------
# Fixture-Bausteine
# ---------------------------------------------------------------------------


@pytest.fixture
def mit(monkeypatch):
    transport_einrichten(monkeypatch)
    return aufzeichner_installieren(monkeypatch)


def _basis_stunde() -> datetime:
    """Heute 13:00 UTC: Wien (UTC+1/+2) und New York (UTC-5/-4) liegen mind. 5 h
    auseinander, die Stundenzeilen unterscheiden sich also in jeder Jahreszeit."""
    return datetime.now(timezone.utc).replace(hour=13, minute=0, second=0, microsecond=0)


#: Betroffene Stunden (UTC) der frischen Reihe: Boeen 10 -> 70 km/h.
BETROFFEN_UTC = [_basis_stunde(), _basis_stunde() + timedelta(hours=1)]


def _reihe(gust_betroffen: float):
    """Stundenreihe 11-18 UTC (Boeen 10 km/h); in `BETROFFEN_UTC` der Wert
    `gust_betroffen`. Format wie die Persistenz (echter Lader)."""
    from services.weather_snapshot import _deserialize_timeseries

    start = _basis_stunde() - timedelta(hours=2)
    rows = []
    for i in range(8):
        t = start + timedelta(hours=i)
        rows.append({"ts": t.isoformat(),
                     "gust_kmh": gust_betroffen if t in BETROFFEN_UTC else 10.0})
    return _deserialize_timeseries({"hourly": rows}, "openmeteo")


def _pwd(gust_max_kmh: float, fetched_at: datetime):
    from services.point_weather import PointWeatherData

    return PointWeatherData(
        id=LOC_ID, name="Ort3120", lat=LAT, lon=LON, timeseries=_reihe(gust_max_kmh),
        aggregated=SegmentWeatherSummary(gust_max_kmh=gust_max_kmh),
        fetched_at=fetched_at, provider="openmeteo",
    )


class _Quelle:
    """Deterministische `LocationWeatherSource` (kein Mock), kein Netz."""

    def fetch(self, point_id, lat, lon, start_hour=None, end_hour=None,
              elevation_m=None, user_id=None):
        return _pwd(70.0, datetime.now(timezone.utc))


def _preset(preset_id: str, **extra) -> dict:
    preset = {
        "id": preset_id, "name": preset_id, "user_id": "unused",
        "location_ids": [LOC_ID], "schedule": "daily", "weekday": 4,
        "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16,
        "empfaenger": [], "letzter_versand": None, "top_ort_letzter_versand": None,
        "created_at": "2026-11-01T00:00:00Z",
        "send_telegram": True, "send_sms": True, "send_premium_sms": True,
        "alert_channel_thresholds": {"premium_sms": "LOW"},
    }
    preset.update(extra)
    return preset


def _aufbau(uid: str, tz_name: str | None, *, anker: datetime | None = None) -> dict:
    """Ort (Wien, optional mit Orts-Zeitzone) + Preset + Delta-Anker."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    save_location(
        SavedLocation(id=LOC_ID, name="Ort3120", lat=LAT, lon=LON, elevation_m=200,
                      timezone=tz_name),
        user_id=uid,
    )
    preset_id = f"cp-3120-{uuid.uuid4().hex[:6]}"
    preset = _preset(preset_id)
    write_compare_briefings(get_data_dir(uid), [preset])
    anker = anker or datetime.now(timezone.utc) - ANKER_ALTER
    CompareWeatherSnapshotService(user_id=uid).save(preset_id, LOC_ID, _pwd(10.0, anker))
    return preset


def _lauf(uid: str) -> tuple[datetime, datetime, int]:
    """Echter Versandpfad des Δ-Alarms. Liefert (vor, nach, ausgeloest)."""
    from services.compare_alert import CompareAlertService

    vor = datetime.now(timezone.utc)
    n = CompareAlertService(
        settings=settings_fuer(uid), user_id=uid, weather_source=_Quelle(),
    ).check_all_compare_presets()
    return vor, datetime.now(timezone.utc), n


def _kanaltexte(mit) -> dict[str, str]:
    """Zugestellte Texte je Kanal (E-Mail: Betreff + Klartext + HTML-Koerper)."""
    return {
        kanal: "\n".join(
            "\n".join(filter(None, [s.get("subject"), s.get("plain_text_body"), s.get("body")]))
            for s in mit.sendungen(kanal)
        )
        for kanal in KANAELE
    }


def _stand(vor: datetime, nach: datetime, tz) -> set[str]:
    return {local_fmt(vor, tz), local_fmt(nach, tz)}


def _enthaelt_eine(text: str, kandidaten: set[str]) -> bool:
    return any(k in text for k in kandidaten)


def _marken(vor: datetime, nach: datetime, tz, kanal: str, *, stunden: bool,
            anker: datetime | None) -> tuple[set[str], set[str]]:
    """(Pflicht-Marken, Stand-Kandidaten) des Kanals in Zone `tz`: Stundenzeilen
    "HH:MM |" (Mail, Telegram) bzw. Zeitspanne "@HH-HH" (SMS, Premium-SMS),
    "verglichen mit HH:MM" (nur Mail); "Stand" (Mail, Telegram) genuegt mit EINEM
    der Kandidaten (Minutenwechsel waehrend des Laufs)."""
    pflicht: set[str] = set()
    if stunden:
        zeiten = [local_fmt(t, tz) for t in BETROFFEN_UTC]
        if kanal in ("sms", "premium_sms"):
            pflicht.add(f"@{zeiten[0][:2]}-{zeiten[-1][:2]}")
        else:
            pflicht.update(f"{z} |" for z in zeiten)
    if kanal == "email" and anker is not None:
        pflicht.add(local_fmt(anker, tz))
    stand = _stand(vor, nach, tz) if kanal in ("email", "telegram") else set()
    return pflicht, stand


def _zone_pruefen(texte: dict[str, str], kanaele, vor, nach, erwartet, verboten, *,
                  stunden: bool = False, anker: datetime | None = None) -> list[str]:
    """Findings: je Kanal fehlt eine Marke der erwarteten Zone bzw. steht eine
    Marke der verbotenen Zone da."""
    fehler = []
    for kanal in kanaele:
        text = texte[kanal]
        pflicht, stand = _marken(vor, nach, erwartet, kanal, stunden=stunden, anker=anker)
        fehler += [f"{kanal}: '{m}' (erwartete Zone) fehlt" for m in sorted(pflicht) if m not in text]
        if stand and not _enthaelt_eine(text, stand):
            fehler.append(f"{kanal}: Stand {sorted(stand)} (erwartete Zone) fehlt")
        falsch_pflicht, falsch_stand = _marken(vor, nach, verboten, kanal, stunden=stunden, anker=anker)
        fehler += [f"{kanal}: '{m}' (falsche Zone) sichtbar"
                   for m in sorted(falsch_pflicht | falsch_stand) if m in text]
    return fehler


# ---------------------------------------------------------------------------
# Test 1 / AC-1 — Versand: Orts-Zeitzone in allen vier Kanaltexten
# ---------------------------------------------------------------------------


def test_versand_zeigt_orts_zeitzone_in_allen_vier_kanaelen(env, mit):  # noqa: F811
    """AC-1: GIVEN Ort bei Wien mit timezone=America/New_York
    WHEN der Δ-Alarm versendet wird
    THEN tragen SMS, Mail, Telegram und Premium-SMS New-York-Zeit (Stand;
    Vergleichsbasis in der Mail) und nicht die Wiener Zeit."""
    uid = frisches_profil()
    anker = datetime.now(timezone.utc) - ANKER_ALTER
    _aufbau(uid, "America/New_York", anker=anker)

    vor, nach, n = _lauf(uid)

    assert n == 1, f"Fixture-Schutz: das Delta muss ausloesen (n={n}, {mit})"
    texte = _kanaltexte(mit)
    for kanal in KANAELE:
        assert texte[kanal], f"Fixture-Schutz: Kanal {kanal} ohne Zustellung: {mit}"
    fehler = _zone_pruefen(texte, KANAELE, vor, nach, NYC, VIE, stunden=True, anker=anker)
    assert not fehler, "AC-1: " + "; ".join(fehler) + f"\nTexte: {texte}"


# ---------------------------------------------------------------------------
# Test 2 / AC-2 — Vorschau = Versand
# ---------------------------------------------------------------------------


def _vorschau(uid: str, preset: dict) -> tuple[datetime, dict, datetime]:
    from services.compare_alert_preview_service import render_compare_alert_preview

    body = {"changes": [{
        "location_id": LOC_ID, "metric": "gust_max_kmh", "old_value": 10.0,
        "new_value": 70.0, "delta": 60.0, "threshold": 20.0, "severity": "major",
        "direction": "increase",
    }]}
    vor = datetime.now(timezone.utc)
    got = render_compare_alert_preview(preset["id"], user_id=uid, body=body)
    return vor, got, datetime.now(timezone.utc)


def _vorschau_texte(got: dict) -> dict[str, str]:
    return {
        "email": "\n".join([got["subject"], got["email_plain"], got["email_html"]]),
        "sms": got["sms"],
        "telegram": got["telegram"],
    }


def test_vorschau_zeigt_dieselbe_orts_zeitzone_wie_der_versand(env):  # noqa: F811
    """AC-2: GIVEN dieselbe Konstellation WHEN die Alarm-Vorschau gebaut wird
    THEN zeigen Mail, SMS und Telegram der Vorschau New-York-Zeit (wie der
    Versand), nicht Wiener Zeit."""
    uid = frisches_profil()
    preset = _aufbau(uid, "America/New_York")

    vor, got, nach = _vorschau(uid, preset)

    texte = _vorschau_texte(got)
    fehler = _zone_pruefen(texte, ("email", "telegram"), vor, nach, NYC, VIE)
    assert not fehler, "AC-2: " + "; ".join(fehler) + f"\nVorschau: {got}"


# ---------------------------------------------------------------------------
# Test 3 / AC-3 — Test-Alarm = echter Alarm
# ---------------------------------------------------------------------------


def test_test_alarm_zeigt_dieselbe_orts_zeitzone_wie_der_echte_alarm(env, mit):  # noqa: F811
    """AC-3: GIVEN dieselbe Konstellation WHEN ein Test-Alarm ausgeloest wird
    THEN tragen Mail, SMS, Premium-SMS und Telegram New-York-Zeit."""
    from services.alert_test_service import AlertTestService

    uid = frisches_profil()
    preset = _aufbau(uid, "America/New_York")

    vor = datetime.now(timezone.utc)
    ergebnis = AlertTestService(user_id=uid, settings=settings_fuer(uid)).senden(preset)
    nach = datetime.now(timezone.utc)

    texte = _kanaltexte(mit)
    for kanal in KANAELE:
        assert texte[kanal], (
            f"Fixture-Schutz: Test-Alarm ohne Zustellung ueber {kanal}: {mit} / {ergebnis}"
        )
    fehler = _zone_pruefen(texte, ("email", "telegram"), vor, nach, NYC, VIE)
    assert not fehler, "AC-3: " + "; ".join(fehler) + f"\nTexte: {texte}"


# ---------------------------------------------------------------------------
# Test 4 / AC-4 — Kontrolle ohne Orts-Zeitzone: Wiener Zeit (Guard)
# ---------------------------------------------------------------------------


def test_ohne_orts_zeitzone_bleibt_wiener_zeit_in_versand_und_vorschau(env, mit):  # noqa: F811
    """AC-4: GIVEN Ort ohne timezone WHEN Versand und Vorschau rendern
    THEN Wiener Zeit (aus den Koordinaten), unveraendert."""
    uid = frisches_profil()
    anker = datetime.now(timezone.utc) - ANKER_ALTER
    preset = _aufbau(uid, None, anker=anker)

    vor, nach, n = _lauf(uid)

    assert n == 1, f"Fixture-Schutz: das Delta muss ausloesen (n={n})"
    texte = _kanaltexte(mit)
    assert not _zone_pruefen(texte, KANAELE, vor, nach, VIE, NYC, stunden=True, anker=anker), texte

    pv, got, pn = _vorschau(uid, preset)
    vorschau = _vorschau_texte(got)
    assert not _zone_pruefen(vorschau, ("email", "telegram"), pv, pn, VIE, NYC), got


# ---------------------------------------------------------------------------
# Test 5 / AC-5 — ungueltige Zeitzone: Rueckfall auf Koordinaten, kein Fehler (Guard)
# ---------------------------------------------------------------------------


def test_ungueltige_orts_zeitzone_faellt_auf_wiener_zeit_zurueck(env, mit):  # noqa: F811
    """AC-5: GIVEN timezone="Kein/Gueltig" WHEN der Δ-Alarm rendert
    THEN Rueckfall auf die Koordinaten-Zone (Wien), ohne Ausnahme."""
    uid = frisches_profil()
    anker = datetime.now(timezone.utc) - ANKER_ALTER
    preset = _aufbau(uid, "Kein/Gueltig", anker=anker)

    vor, nach, n = _lauf(uid)

    assert n == 1, f"Fixture-Schutz: das Delta muss ausloesen (n={n})"
    texte = _kanaltexte(mit)
    assert not _zone_pruefen(texte, KANAELE, vor, nach, VIE, NYC, stunden=True, anker=anker), texte

    pv, got, pn = _vorschau(uid, preset)  # darf nicht werfen
    vorschau = _vorschau_texte(got)
    assert not _zone_pruefen(vorschau, ("email", "telegram"), pv, pn, VIE, NYC), got


# ---------------------------------------------------------------------------
# Test 6 / AC-6 — Trip-Δ-Alarm unveraendert: Zeit aus Segment-Koordinaten (Guard)
# ---------------------------------------------------------------------------


def test_trip_delta_alarm_nutzt_weiter_segment_koordinaten():
    """AC-6: GIVEN Trip-Δ-Alarm WHEN gerendert THEN Anker-Zeit in der aus den
    Segment-Koordinaten abgeleiteten Zone (keine Orts-Zeitzone)."""
    from tests.helpers.alert_log_fixtures import LAT as TLAT, LON as TLON
    from tests.tdd.test_alert_reference_timestamp import _lauf as trip_lauf
    from utils.timezone import tz_for_coords

    anker = datetime.now(timezone.utc) - timedelta(hours=3)
    _ausgeloest, mails = trip_lauf(f"tdd-3120-trip-{uuid.uuid4().hex[:8]}", "trip-3120", anker)

    assert mails, "Fixture-Schutz: es muss eine Mail geben"
    assert local_fmt(anker, tz_for_coords(TLAT, TLON)) in mails[-1][1]
