"""TDD RED — Issue #2015, Punkte C4-65 und C4-36 (Zeitzonen-Produktfehler).

C4-65: ``ComparisonResult.created_at`` kam aus ``datetime.now`` (naive
PROZESS-Lokalzeit). ``local_stamp()`` liest naive Zeitstempel als UTC
(Hausnorm #1345) -> auf einem Server ausserhalb von UTC zeigt die
Vergleichs-Mail eine falsche "Erstellt:"-Zeit. Gleiche Bugklasse:
``TripReportConfig.updated_at``-Rueckfall im Loader und der Open-Meteo-
``start_date``-Rueckfall (Anfrage laeuft in ``timezone="UTC"``).

C4-36: die Kopfzeile der Vergleichs-Mail nahm die Zone von ``locations[0]``
und fiel bei unaufloesbarem erstem Ort still auf UTC, obwohl ein spaeterer
Ort eine Zone traegt. Ebenso die Alarm-Vorschau (Versand nutzt bereits
``first_resolvable_tz`` -> Vorschau = Versand).

Kern-Schicht: echte DTOs, echte Renderer, kein Netz, kein Mock/patch. Die
einzige Naht ist ein aufzeichnender Spion an der Open-Meteo-HTTP-Grenze
(``_request``), der die tatsaechlich gebauten Anfrageparameter festhaelt.
Die Prozess-Zeitzone wird ueber ``TZ`` + ``time.tzset()`` umgestellt (am
Ende immer zurueckgesetzt).
"""
from __future__ import annotations

import os
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.user import ComparisonResult, LocationResult, SavedLocation
from output.renderers.comparison import render_comparison_text
from output.renderers.email.compare_html import render_compare_html
from tests.helpers.ampel_allgemein import PRESET_ALLGEMEIN
from utils.timezone import local_stamp

WIEN = ZoneInfo("Europe/Vienna")


@pytest.fixture
def prozess_zone():
    """Setzt die Prozess-Zeitzone (TZ + tzset) und stellt sie danach wieder her."""
    alt = os.environ.get("TZ")

    def setzen(name: str) -> None:
        os.environ["TZ"] = name
        time.tzset()

    yield setzen
    if alt is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = alt
    time.tzset()


def _ort(oid: str, name: str, *, tz: str | None, lat, lon) -> LocationResult:
    return LocationResult(location=SavedLocation(
        id=oid, name=name, lat=lat, lon=lon, elevation_m=600, timezone=tz,
    ))


def _beide_teile(result: ComparisonResult) -> tuple[str, str]:
    html = render_compare_html(result, preset=PRESET_ALLGEMEIN)
    text = render_comparison_text(result, preset=PRESET_ALLGEMEIN)
    return html, text


def _erstellt_zeile(text: str) -> str:
    zeilen = [z for z in text.splitlines() if "Erstellt" in z]
    assert zeilen, f"Klartext ohne Erstellt-Zeile:\n{text[:600]}"
    return zeilen[0]


# ─────────────────────────── C4-65: created_at ───────────────────────────────

def test_erstellt_zeit_folgt_weltzeit_nicht_prozesszone(prozess_zone):
    """GIVEN ein Server in America/Los_Angeles und ein Vergleich mit einem Ort
    in Europe/Vienna WHEN ein ComparisonResult ohne created_at entsteht (wie in
    ComparisonEngine.run) und die Mail gerendert wird THEN zeigt die Kopfzeile
    (HTML + Klartext) die Wiener Uhrzeit der echten Jetztzeit, nicht die um
    den LA-Versatz verschobene."""
    prozess_zone("America/Los_Angeles")
    vorher = datetime.now(timezone.utc).replace(tzinfo=None)
    result = ComparisonResult(
        locations=[_ort("w", "Wien", tz="Europe/Vienna", lat=48.2, lon=16.37)],
        time_window=(9, 16), target_date=date.today(),
    )
    nachher = datetime.now(timezone.utc).replace(tzinfo=None)
    html, text = _beide_teile(result)

    erwartet_html = {local_stamp(t, WIEN) for t in (vorher, nachher)}
    erwartet_text = {local_stamp(t, WIEN, "%d.%m.%Y %H:%M") for t in (vorher, nachher)}
    assert any(s in html for s in erwartet_html), (
        f"HTML-Kopfzeile zeigt nicht die Wiener Jetztzeit {erwartet_html}; "
        f"created_at={result.created_at!r}"
    )
    zeile = _erstellt_zeile(text)
    assert any(s in zeile for s in erwartet_text), (
        f"Klartext-Kopfzeile {zeile!r} zeigt nicht {erwartet_text}"
    )


def test_loader_updated_at_rueckfall_ist_weltzeit(prozess_zone):
    """GIVEN ein gespeicherter Trip mit report_config ohne updated_at auf einem
    Server ausserhalb von UTC WHEN er geladen wird THEN ist updated_at ein
    zonenbehafteter UTC-Zeitpunkt nahe der echten Jetztzeit (wie das Modell)."""
    from app.loader import load_trip_from_dict

    prozess_zone("America/Los_Angeles")
    trip = load_trip_from_dict({
        "id": "t2015", "name": "Zonen-Trip", "stages": [], "report_config": {},
    })
    stempel = trip.report_config.updated_at
    assert stempel.tzinfo is not None, f"updated_at naiv (Prozess-Lokalzeit): {stempel!r}"
    assert abs(stempel - datetime.now(timezone.utc)) < timedelta(minutes=1)


def test_openmeteo_startdatum_ist_utc_tag(prozess_zone, monkeypatch):
    """GIVEN ein Server, dessen Kalendertag vom UTC-Tag abweicht WHEN Open-Meteo
    nur mit Enddatum abgefragt wird THEN ist start_date der UTC-Tag (die
    Anfrage stellt timezone="UTC")."""
    from app.config import Location
    from providers.base import ProviderRequestError
    from providers.openmeteo import OpenMeteoProvider

    # Zone so waehlen, dass der Prozess-Kalendertag JETZT vom UTC-Tag abweicht
    # (UTC+14 ab 10 Uhr UTC, sonst UTC-12) — sonst waere der Test nicht rot.
    stunde = datetime.now(timezone.utc).hour
    prozess_zone("Etc/GMT-14" if stunde >= 10 else "Etc/GMT+12")

    gesehen: list[dict] = []

    def spion(self, endpoint, params, deadline_at=None):
        gesehen.append(dict(params))
        raise ProviderRequestError("openmeteo", "abgebrochen (Test)", status_code=400)

    monkeypatch.setattr(OpenMeteoProvider, "_request", spion)
    utc_vorher = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with pytest.raises(ProviderRequestError):
        OpenMeteoProvider().fetch_forecast(
            Location(latitude=47.27, longitude=11.39, name="Innsbruck"),
            end=datetime.now(timezone.utc) + timedelta(days=2),
            enrich_ensemble=False, enrich_snow=False,
        )
    utc_nachher = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    assert gesehen, "Spion wurde nicht aufgerufen"
    assert gesehen[0]["timezone"] == "UTC"
    assert gesehen[0]["start_date"] in {utc_vorher, utc_nachher}, (
        f"start_date={gesehen[0]['start_date']} ist nicht der UTC-Tag {utc_vorher}"
    )


# ───────────────────── C4-36: erster aufloesbarer Ort ────────────────────────

FEST_UTC = datetime(2026, 1, 15, 12, 0)  # naive UTC -> Wien 13:00 (CET)


def _vergleich_erster_ort_ohne_zone() -> ComparisonResult:
    return ComparisonResult(
        locations=[
            _ort("x", "Ohne Zone", tz=None, lat=None, lon=None),
            _ort("w", "Wien", tz="Europe/Vienna", lat=48.2, lon=16.37),
        ],
        time_window=(9, 16), target_date=date(2026, 1, 15), created_at=FEST_UTC,
    )


def test_kopfzeile_nimmt_ersten_aufloesbaren_ort():
    """GIVEN ein Vergleich, dessen erster Ort weder Zone noch Koordinaten hat,
    der zweite aber Europe/Vienna WHEN die Mail gerendert wird THEN zeigen
    HTML- und Klartext-Kopfzeile Wiener Zeit (13:00 CET), nicht UTC."""
    html, text = _beide_teile(_vergleich_erster_ort_ohne_zone())
    assert "13:00 (CET)" in html, "HTML-Kopfzeile faellt auf UTC statt Wien"
    assert "12:00 (UTC)" not in html
    zeile = _erstellt_zeile(text)
    assert "15.01.2026 13:00 (CET)" in zeile, f"Klartext-Kopfzeile: {zeile!r}"


def test_alarm_vorschau_amtlich_nimmt_ersten_aufloesbaren_ort(tmp_path, monkeypatch):
    """GIVEN ein Orts-Vergleich (erster Ort ohne Zone/Koordinaten, zweiter Ort
    Europe/Vienna) WHEN die amtliche Alarm-Vorschau abgerufen wird THEN stehen
    die Gueltigkeitszeiten in Wiener Zeit, nicht in UTC (Vorschau = Versand)."""
    from app import loader as app_loader
    from app.loader import get_data_dir, save_location
    from services.compare_alert_preview_service import render_compare_alert_preview
    from tests.helpers.compare_briefings import write_compare_briefings

    data_root = tmp_path / "data"
    data_root.mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app_loader, "_DATA_ROOT", str(data_root))
    user_id = f"tdd-2015-{uuid.uuid4().hex[:8]}"

    save_location(SavedLocation(id="x", name="Ohne Zone", lat=None, lon=None,
                                elevation_m=600), user_id=user_id)
    save_location(SavedLocation(id="w", name="Wien", lat=48.2, lon=16.37,
                                elevation_m=170, timezone="Europe/Vienna"), user_id=user_id)
    write_compare_briefings(get_data_dir(user_id), [{
        "id": "cp-2015", "name": "Zonen-Vergleich", "user_id": user_id,
        "location_ids": ["x", "w"], "schedule": "daily", "profil": "ALLGEMEIN",
        "empfaenger": ["a@example.invalid"], "created_at": "2026-07-01T00:00:00Z",
    }])
    # Warnzeitraum mit eindeutiger Stundenlage: Beginn 03:00 UTC morgen.
    start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=3, minute=0, second=0, microsecond=0,
    )
    body = {"official": [{
        "source": "geosphere_warn", "hazard": "thunderstorm", "level": 3,
        "label": "Gewitter", "valid_from": start.isoformat(),
        "valid_to": (start + timedelta(hours=6)).isoformat(),
        "region_label": "Wien", "location_ids": ["w"],
    }]}
    got = render_compare_alert_preview("cp-2015", user_id=user_id, body=body)
    wien = f"· {start.astimezone(WIEN):%H:%M}–{start.astimezone(WIEN) + timedelta(hours=6):%H:%M}"
    gueltig = [z for z in got["email_plain"].splitlines() if z.startswith("Gültig")]
    assert gueltig, f"Vorschau ohne Gueltig-Zeile:\n{got['email_plain']}"
    assert wien in gueltig[0], (
        f"Gueltig-Zeile {gueltig[0]!r} nicht in Wiener Zeit ({wien}), sondern UTC"
    )


def test_nicht_zugestellt_hinweis_nimmt_ersten_aufloesbaren_ort():
    """Adversary F001: GIVEN ein Vergleich (erster Ort ohne Zone/Koordinaten,
    zweiter Europe/Vienna) mit einer nicht zugestellten Meldung um 17:30 UTC
    WHEN die Mail gerendert wird THEN steht die Meldungszeit im Klartext UND im
    HTML in Wiener Zeit (18:30), dieselbe Zeitbasis wie die Kopfzeile."""
    from services.alert_log import UndeliveredIncident

    vorfall = UndeliveredIncident(
        at=datetime(2026, 1, 14, 17, 30, tzinfo=timezone.utc), channels=("sms",),
        reasons=("quiet_hours",), metrics=(("wind", "max"),), hazards=(),
        trigger="forecast_change",
    )
    result = _vergleich_erster_ort_ohne_zone()
    html = render_compare_html(result, preset=PRESET_ALLGEMEIN, undelivered=[vorfall])
    text = render_comparison_text(result, preset=PRESET_ALLGEMEIN, undelivered=[vorfall])
    for teil, inhalt in (("Klartext", text), ("HTML", html)):
        assert "14.01. 18:30" in inhalt, f"{teil}: Hinweis nicht in Wiener Zeit (18:30)"
        assert "14.01. 17:30" not in inhalt, f"{teil}: Hinweis in UTC (17:30)"
