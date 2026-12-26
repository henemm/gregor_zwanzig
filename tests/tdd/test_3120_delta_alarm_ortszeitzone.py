"""TDD RED — Issue #3120: Δ-Alarm des Ortsvergleichs zeigt die Orts-Zeitzone.

Spec: docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md (AC-1 bis AC-8).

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

import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.loader import get_data_dir, get_locations_dir, load_all_locations, save_location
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


# Kontext-Anker der Uhrzeit-Marken (#4054): "Stand" und "Vergleichsbasis" stehen im
# Text als "Stand: heute HH:MM" bzw. "verglichen mit [gestern ]HH:MM". Die blosse
# Uhrzeit "HH:MM" taucht daneben in den Stundenzeilen auf (je nach Tageszeit des
# Laufs deckt sie sich dann zufaellig mit der Stundenzeile der anderen Zone) --
# gepruefte wird deshalb nur die Uhrzeit HINTER dem Anker, nie irgendein Vorkommen.
STAND_ANKER = "Stand"
BASIS_ANKER = "verglichen mit"


def _nach_anker(text: str, anker: str, zeiten: set[str]) -> bool:
    """True, wenn eine der Uhrzeiten `zeiten` unmittelbar hinter `anker` steht
    (hoechstens ein Tagesbezug wie "heute"/"gestern" dazwischen)."""
    for z in zeiten:
        if re.search(re.escape(anker) + r":?\s+(?:[^\s<:|·]+\s+)?" + re.escape(z) + r"(?!\d)", text):
            return True
    return False


def _marken(vor: datetime, nach: datetime, tz, kanal: str, *, stunden: bool,
            anker: datetime | None) -> tuple[set[str], set[str], set[str]]:
    """(Pflicht-Marken, Stand-Kandidaten, Vergleichsbasis) des Kanals in Zone `tz`:
    Stundenzeilen "HH:MM |" (Mail, Telegram) bzw. Zeitspanne "@HH-HH" (SMS,
    Premium-SMS); "Stand" (Mail, Telegram) genuegt mit EINEM der Kandidaten
    (Minutenwechsel waehrend des Laufs); die Vergleichsbasis (nur Mail) steht hinter
    "verglichen mit" (Kontext-Anker, siehe `_nach_anker`)."""
    pflicht: set[str] = set()
    if stunden:
        zeiten = [local_fmt(t, tz) for t in BETROFFEN_UTC]
        if kanal in ("sms", "premium_sms"):
            pflicht.add(f"@{zeiten[0][:2]}-{zeiten[-1][:2]}")
        else:
            pflicht.update(f"{z} |" for z in zeiten)
    basis = {local_fmt(anker, tz)} if kanal == "email" and anker is not None else set()
    stand = _stand(vor, nach, tz) if kanal in ("email", "telegram") else set()
    return pflicht, stand, basis


def _zone_pruefen(texte: dict[str, str], kanaele, vor, nach, erwartet, verboten, *,
                  stunden: bool = False, anker: datetime | None = None) -> list[str]:
    """Findings: je Kanal fehlt eine Marke der erwarteten Zone bzw. steht eine
    Marke der verbotenen Zone da."""
    fehler = []
    for kanal in kanaele:
        text = texte[kanal]
        pflicht, stand, basis = _marken(vor, nach, erwartet, kanal, stunden=stunden, anker=anker)
        fehler += [f"{kanal}: '{m}' (erwartete Zone) fehlt" for m in sorted(pflicht) if m not in text]
        if stand and not _nach_anker(text, STAND_ANKER, stand):
            fehler.append(f"{kanal}: Stand {sorted(stand)} (erwartete Zone) fehlt")
        if basis and not _nach_anker(text, BASIS_ANKER, basis):
            fehler.append(f"{kanal}: Vergleichsbasis {sorted(basis)} (erwartete Zone) fehlt")
        f_pflicht, f_stand, f_basis = _marken(vor, nach, verboten, kanal, stunden=stunden, anker=anker)
        fehler += [f"{kanal}: '{m}' (falsche Zone) sichtbar" for m in sorted(f_pflicht) if m in text]
        if _nach_anker(text, STAND_ANKER, f_stand):
            fehler.append(f"{kanal}: Stand {sorted(f_stand)} (falsche Zone) sichtbar")
        if _nach_anker(text, BASIS_ANKER, f_basis):
            fehler.append(f"{kanal}: Vergleichsbasis {sorted(f_basis)} (falsche Zone) sichtbar")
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


def _frische_reihe_pflanzen(tmp_path, monkeypatch) -> None:
    """Frisch-Abruf der Vorschau/des Test-Alarms (``compare_preview_point``) ueber
    die produktive Offline-Naht ``GZ_TEST_FIXTURE_DIR`` (FixtureProvider, kein
    Mock): Boeen 70 km/h in den Stunden ``BETROFFEN_UTC``, sonst 10 km/h. Gegen den
    Anker (alles 10 km/h) entstehen so dieselben Stundenzeilen wie im Versand."""
    from tests.tdd.test_alert_hour_rows import _plant

    heute0 = _basis_stunde().replace(hour=0)
    _plant(tmp_path, monkeypatch, "f3120",
           {int((t - heute0).total_seconds() // 3600): 70.0 for t in BETROFFEN_UTC})


def _vorschau_texte(got: dict) -> dict[str, str]:
    return {
        "email": "\n".join([got["subject"], got["email_plain"], got["email_html"]]),
        "sms": got["sms"],
        "telegram": got["telegram"],
    }


def test_vorschau_zeigt_dieselbe_orts_zeitzone_wie_der_versand(env, tmp_path, monkeypatch):  # noqa: F811
    """AC-2: GIVEN dieselbe Konstellation WHEN die Alarm-Vorschau gebaut wird
    THEN zeigen Mail, SMS und Telegram der Vorschau New-York-Zeit (wie der
    Versand: Stand und Stundenzeilen), nicht Wiener Zeit."""
    uid = frisches_profil()
    preset = _aufbau(uid, "America/New_York")
    _frische_reihe_pflanzen(tmp_path, monkeypatch)

    vor, got, nach = _vorschau(uid, preset)

    texte = _vorschau_texte(got)
    fehler = _zone_pruefen(texte, ("email", "sms", "telegram"), vor, nach, NYC, VIE, stunden=True)
    assert not fehler, "AC-2: " + "; ".join(fehler) + f"\nVorschau: {got}"


# ---------------------------------------------------------------------------
# Test 3 / AC-3 — Test-Alarm = echter Alarm
# ---------------------------------------------------------------------------


def test_test_alarm_zeigt_dieselbe_orts_zeitzone_wie_der_echte_alarm(env, mit, tmp_path, monkeypatch):  # noqa: F811
    """AC-3: GIVEN dieselbe Konstellation WHEN ein Test-Alarm ausgeloest wird
    THEN tragen Mail, SMS, Premium-SMS und Telegram New-York-Zeit (Stand und
    Stundenzeilen)."""
    from services.alert_test_service import AlertTestService

    uid = frisches_profil()
    preset = _aufbau(uid, "America/New_York")
    _frische_reihe_pflanzen(tmp_path, monkeypatch)

    vor = datetime.now(timezone.utc)
    ergebnis = AlertTestService(user_id=uid, settings=settings_fuer(uid)).senden(preset)
    nach = datetime.now(timezone.utc)

    texte = _kanaltexte(mit)
    for kanal in KANAELE:
        assert texte[kanal], (
            f"Fixture-Schutz: Test-Alarm ohne Zustellung ueber {kanal}: {mit} / {ergebnis}"
        )
    fehler = _zone_pruefen(texte, KANAELE, vor, nach, NYC, VIE, stunden=True)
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


# ---------------------------------------------------------------------------
# Test 7 / AC-7 — Ablage: Orts-Zeitzone wird geladen und beim Speichern erhalten
# ---------------------------------------------------------------------------


def _ortsdatei(uid: str, loc_id: str, **extra) -> dict:
    """Ort-Datei wie Go sie schreibt (`timezone` nur, wenn gesetzt)."""
    daten = {"id": loc_id, "name": f"Ort-{loc_id}", "lat": LAT, "lon": LON,
             "elevation_m": 200, "activity_profile": "allgemein", **extra}
    ordner = get_locations_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{loc_id}.json").write_text(json.dumps(daten), encoding="utf-8")
    return daten


def _datei(uid: str, loc_id: str) -> dict:
    return json.loads((get_locations_dir(uid) / f"{loc_id}.json").read_text(encoding="utf-8"))


def test_ablage_laedt_und_erhaelt_orts_zeitzone_je_nutzer(env):  # noqa: F811
    """AC-7: GIVEN Ort-Datei von Nutzer A mit "timezone": "America/New_York"
    WHEN Python die Orte laedt und den Ort ohne Zeitzone wieder speichert
    THEN traegt der geladene Ort die Zone, die Datei behaelt sie; ein Ort ohne
    Feld bleibt ohne Feld; Nutzer B sieht die Zone von A nicht."""
    uid_a = f"ort3120a-{uuid.uuid4().hex[:8]}"
    uid_b = f"ort3120b-{uuid.uuid4().hex[:8]}"
    _ortsdatei(uid_a, "loc-ny", timezone="America/New_York")
    _ortsdatei(uid_a, "loc-ohne")
    _ortsdatei(uid_b, "loc-b")

    orte_a = {o.id: o for o in load_all_locations(user_id=uid_a)}
    assert set(orte_a) == {"loc-ny", "loc-ohne"}, f"Fixture-Schutz: {orte_a}"
    assert orte_a["loc-ny"].timezone == "America/New_York", (
        f"AC-7: geladener Ort traegt keine Orts-Zeitzone: {orte_a['loc-ny'].timezone!r}"
    )
    assert orte_a["loc-ohne"].timezone is None

    # Speichern eines Objekts OHNE Zeitzone (z.B. alter Python-Schreibweg)
    save_location(
        SavedLocation(id="loc-ny", name="Ort-loc-ny", lat=LAT, lon=LON, elevation_m=200),
        user_id=uid_a,
    )
    save_location(orte_a["loc-ohne"], user_id=uid_a)
    assert _datei(uid_a, "loc-ny").get("timezone") == "America/New_York", (
        f"AC-7: save_location hat die Orts-Zeitzone aus der Datei entfernt: {_datei(uid_a, 'loc-ny')}"
    )
    assert "timezone" not in _datei(uid_a, "loc-ohne"), (
        f"AC-7: Ort ohne Zeitzone hat nach dem Speichern ein Feld: {_datei(uid_a, 'loc-ohne')}"
    )

    # Mandantentrennung: Nutzer B sieht nur seinen Ort, ohne Zone von A
    orte_b = load_all_locations(user_id=uid_b)
    assert [o.id for o in orte_b] == ["loc-b"], orte_b
    assert all(o.timezone is None for o in orte_b), orte_b
    assert "timezone" not in _datei(uid_b, "loc-b")


# ---------------------------------------------------------------------------
# Test 8 / AC-8 — Buendel aus zwei Orten: Stundenzeilen je Ort in eigener Zone
# ---------------------------------------------------------------------------

NY_ID, NY_NAME = "loc-3120-ny", "OrtNewYork"
WI_ID, WI_NAME = "loc-3120-wi", "OrtWien"
#: Ort mit Zone, dessen Kennung NACH `WI_ID` sortiert: der Versand buendelt die
#: Orte nach sortierter Kennung, so steht der Ort mit Zone an zweiter Stelle.
NY_ID_SPAET = "loc-3120-zz-ny"
ORTE_8 = {NY_ID: (NY_NAME, LAT, LON), NY_ID_SPAET: (NY_NAME, LAT, LON),
          WI_ID: (WI_NAME, LAT + 0.01, LON + 0.01)}


def _pwd_ort(loc_id: str, gust_max_kmh: float, fetched_at: datetime):
    from services.point_weather import PointWeatherData

    name, lat, lon = ORTE_8[loc_id]
    return PointWeatherData(
        id=loc_id, name=name, lat=lat, lon=lon, timeseries=_reihe(gust_max_kmh),
        aggregated=SegmentWeatherSummary(gust_max_kmh=gust_max_kmh),
        fetched_at=fetched_at, provider="openmeteo",
    )


class _QuelleZweiOrte:
    """Deterministische Quelle fuer zwei Orte (kein Mock, kein Netz)."""

    def fetch(self, point_id, lat, lon, start_hour=None, end_hour=None,
              elevation_m=None, user_id=None):
        return _pwd_ort(point_id, 70.0, datetime.now(timezone.utc))


def _aufbau_zwei_orte(uid: str, reihenfolge: list[str]) -> dict:
    """Zwei Orte in Preset-Reihenfolge `reihenfolge`; der Ort mit New-York-Zone
    ist der mit dem Namen `NY_NAME`."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    for loc_id in reihenfolge:
        tz_name = "America/New_York" if ORTE_8[loc_id][0] == NY_NAME else None
        name, lat, lon = ORTE_8[loc_id]
        save_location(SavedLocation(id=loc_id, name=name, lat=lat, lon=lon,
                                    elevation_m=200, timezone=tz_name), user_id=uid)
    preset_id = f"cp-3120b-{uuid.uuid4().hex[:6]}"
    preset = _preset(preset_id, location_ids=list(reihenfolge))
    write_compare_briefings(get_data_dir(uid), [preset])
    anker = datetime.now(timezone.utc) - ANKER_ALTER
    snap = CompareWeatherSnapshotService(user_id=uid)
    for loc_id in reihenfolge:
        snap.save(preset_id, loc_id, _pwd_ort(loc_id, 10.0, anker))
    return preset


def _stundenzeilen(tz) -> set[str]:
    return {f"{local_fmt(t, tz)} |" for t in BETROFFEN_UTC}


def _abschnitt(text: str, name: str, andere: str) -> str:
    """Textstueck ab der (ersten) Nennung von `name` bis zur Nennung von `andere`
    danach (bzw. Textende)."""
    start = text.find(name)
    assert start >= 0, f"Fixture-Schutz: Ort {name} fehlt im Text: {text}"
    ende = text.find(andere, start + len(name))
    return text[start:] if ende < 0 else text[start:ende]


@pytest.mark.parametrize("reihenfolge", [[NY_ID, WI_ID], [WI_ID, NY_ID_SPAET]],
                         ids=["zone-zuerst", "zone-zuletzt"])
def test_buendel_zwei_orte_zeigt_stundenzeilen_je_ort_in_eigener_zone(env, mit, reihenfolge):  # noqa: F811
    """AC-8: GIVEN Δ-Buendel aus zwei Orten (New York-Zone / ohne Zone, beide bei
    Wien) WHEN der Alarm versendet wird THEN zeigen Mail und die Telegram-Blase
    je Ort die Stundenzeilen in der eigenen Zone -- unabhaengig davon, an
    welcher Stelle der Ort mit Zone steht."""
    uid = frisches_profil()
    _aufbau_zwei_orte(uid, reihenfolge)

    n = _lauf_zwei_orte(uid)

    assert n >= 1, f"Fixture-Schutz: das Delta muss ausloesen (n={n}, {mit})"
    fehler: list[str] = []

    mail = "\n".join(filter(None, [s.get("plain_text_body") for s in mit.sendungen("email")]))
    assert mail, f"Fixture-Schutz: keine Mail zugestellt: {mit}"
    for name, andere, soll, nicht in ((NY_NAME, WI_NAME, NYC, VIE), (WI_NAME, NY_NAME, VIE, NYC)):
        teil = _abschnitt(mail, name, andere)
        fehler += [f"Mail/{name}: '{z}' (eigene Zone) fehlt" for z in sorted(_stundenzeilen(soll)) if z not in teil]
        fehler += [f"Mail/{name}: '{z}' (fremde Zone) sichtbar" for z in sorted(_stundenzeilen(nicht)) if z in teil]

    blasen = [s.get("body") or "" for s in mit.sendungen("telegram")]
    assert len(blasen) == 2, f"Fixture-Schutz: Telegram muss je Ort eine Blase senden: {blasen}"
    for name, soll, nicht in ((NY_NAME, NYC, VIE), (WI_NAME, VIE, NYC)):
        blase = [b for b in blasen if name in b]
        assert len(blase) == 1, f"Fixture-Schutz: genau eine Blase fuer {name}: {blasen}"
        fehler += [f"Telegram/{name}: '{z}' (eigene Zone) fehlt" for z in sorted(_stundenzeilen(soll)) if z not in blase[0]]
        fehler += [f"Telegram/{name}: '{z}' (fremde Zone) sichtbar" for z in sorted(_stundenzeilen(nicht)) if z in blase[0]]

    assert not fehler, "AC-8: " + "; ".join(fehler) + f"\nMail: {mail}\nTelegram: {blasen}"


def _lauf_zwei_orte(uid: str) -> int:
    """Echter Versandpfad des Δ-Alarms mit zwei Orten."""
    from services.compare_alert import CompareAlertService

    return CompareAlertService(
        settings=settings_fuer(uid), user_id=uid, weather_source=_QuelleZweiOrte(),
    ).check_all_compare_presets()


# ---------------------------------------------------------------------------
# #4054 — uhrzeitunabhaengig: eingefrorene Uhr rund um die kritischen Zeitpunkte
# ---------------------------------------------------------------------------

#: UTC-Uhrzeiten (volle Stunde + 30 s: Wiener Stand "HH:00"), bei denen die Marke
#: einer Zone frueher zufaellig mit einer Stundenzeile der anderen Zone kollidierte
#: (07/08: Stand = NY-Stundenzeile; 17-23: Stand = Zeile der Fremdmetriken im
#: Test-Alarm) plus Tagesgrenzen und der ~19:00-MEZ-Fall aus dem CI-Lauf.
EINGEFROREN_UTC = ["00:00:30", "07:00:30", "08:00:30", "17:59:30", "18:00:30",
                   "19:00:30", "23:59:30"]


@pytest.mark.parametrize("uhr", EINGEFROREN_UTC)
def test_zonen_marken_haengen_nicht_an_der_uhrzeit_des_laufs(env, mit, tmp_path, monkeypatch, uhr):  # noqa: F811
    """AC-1/AC-3/AC-4 bei eingefrorener Uhr: Versand und Test-Alarm zeigen die
    erwartete Zone, nie die falsche -- zu jeder Tageszeit des Laufs."""
    from freezegun import freeze_time
    from services.alert_test_service import AlertTestService

    heute = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with freeze_time(f"{heute} {uhr}", tick=True):
        uid = frisches_profil()
        anker = datetime.now(timezone.utc) - ANKER_ALTER
        _aufbau(uid, "America/New_York", anker=anker)
        vor, nach, n = _lauf(uid)
        assert n == 1, f"Fixture-Schutz: das Delta muss ausloesen (n={n}, {mit})"
        fehler = _zone_pruefen(_kanaltexte(mit), KANAELE, vor, nach, NYC, VIE,
                               stunden=True, anker=anker)
        assert not fehler, f"{uhr} Versand: " + "; ".join(fehler)

        mit.leeren()  # Test-Alarm getrennt vom Versand pruefen
        uid2 = frisches_profil()
        preset = _aufbau(uid2, "America/New_York")
        _frische_reihe_pflanzen(tmp_path, monkeypatch)
        vor = datetime.now(timezone.utc)
        AlertTestService(user_id=uid2, settings=settings_fuer(uid2)).senden(preset)
        nach = datetime.now(timezone.utc)
        fehler = _zone_pruefen(_kanaltexte(mit), KANAELE, vor, nach, NYC, VIE, stunden=True)
        assert not fehler, f"{uhr} Test-Alarm: " + "; ".join(fehler)
