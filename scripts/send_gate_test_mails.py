#!/usr/bin/env python3
"""Renderer-Mail-Gate (#811) — Nachweis-Sender fuer Issue #1233 / #1216-WarnBlock.

SICHERHEIT (HART):
  - Sendet AUSSCHLIESSLICH ueber `Settings.for_testing()`. Das #1122-Default-
    Deny in `app.config.Settings` lenkt jeden Versand ueber diesen Weg auf das
    lokale Stalwart-Testpostfach (mail.henemm.com) um -- KEIN Resend-Versand,
    KEIN Produktivkontingent.
  - Empfaenger ist immer `gregor-test@henemm.com` (Test-Postfach), NIE eine
    echte Nutzer-Adresse.
  - Alle Inhalte sind SYNTHETISCHE Fixture-Daten (Vorbild: tests/tdd/
    test_official_alert_standalone_render.py, test_warn_block_render.py,
    test_warn_block_trip_placement.py, test_warn_block_compare_banner.py,
    tests/tdd/test_issue_811_mode_matrix.py). Es werden NIE echte Nutzerdaten
    aus data/users/<realer_user> gelesen.
  - Kein git-Zugriff, keine Aenderung an Validatoren/Hooks.

ZWECK: Erzeugt fuer die drei Mail-Pfade, die der Renderer-Mail-Gate (#811)
fuer commit-2 (#1233 amtliche-Warnung-Redesign + #1216 eingebetteter
WarnBlock) verlangt, echte zugestellte Test-Mails, gegen die die
kanonischen Validatoren (official_alert_mail_validator.py,
briefing_mail_validator.py, optional email_spec_validator.py) laufen
koennen:

  (a) Standalone amtliche Warnung   -> X-GZ-Mail-Type: official-alert
  (b) Trip-Briefing (full) + WarnBlock -> X-GZ-Mail-Type: trip-briefing,
                                          X-GZ-Format: full
  (c) Orts-Vergleich + WarnBlock     -> X-GZ-Mail-Type: compare

Idempotent nutzbar: jeder Lauf erzeugt einen frischen Zufalls-Token im
Betreff, keine Seiteneffekte auf persistente Daten (data/users/ bleibt
unberuehrt -- der Trip fuer den Official-Alert-Pfad existiert nur transient
im Speicher, wird NICHT gespeichert).

Usage:
    uv run python3 scripts/send_gate_test_mails.py                # alle drei
    uv run python3 scripts/send_gate_test_mails.py --only official
    uv run python3 scripts/send_gate_test_mails.py --only briefing
    uv run python3 scripts/send_gate_test_mails.py --only compare
    uv run python3 scripts/send_gate_test_mails.py --lang en --only radar
    uv run python3 scripts/send_gate_test_mails.py --only radar-compare   # #2902
    uv run python3 scripts/send_gate_test_mails.py --only deviation   # #3626
    uv run python3 scripts/send_gate_test_mails.py --only official-compare   # #3628

#3628: radar, radar-compare, official und official-compare bauen Trip-/Vergleichs-
name, Orte und Ruhezeit aus ``ALARM_SOLL_FIXTURES`` und geben je Mail den fertigen
Prueferaufruf (``--konfig``, ``--kontext``, ``--subject-contains``, ``--lang``) aus.

--lang en (Issue #2681): Inhalt, Betreff und X-GZ-Lang englisch, Empfaenger die
Subadresse gregor-test+en@henemm.com (Nutzer ``en`` der zweisprachigen
/e2e-verify-Laeufe). Default ``de`` ist byte-gleich zum bisherigen Verhalten.
Nur aus /home/hem/gregor_zwanzig_staging: aus jedem anderen Checkout bricht
``--lang en`` vor dem Versand mit Exit 3 ab (Herkunftssperre #1476, #2813).
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from app.ampel import resolve_ampel  # noqa: E402
from app.config import Settings  # noqa: E402
from app.origin_guard import classify_origin  # noqa: E402
from app.metric_catalog import build_default_display_config  # noqa: E402
from app.models import (  # noqa: E402
    ForecastDataPoint, ForecastMeta, GPXPoint, NormalizedTimeseries, Provider,
    SegmentWeatherData, SegmentWeatherSummary, ThunderLevel, TripSegment,
)
from app.profile import ActivityProfile  # noqa: E402
from app.trip import Stage, Trip, Waypoint  # noqa: E402
from app.user import ComparisonResult, LocationResult, SavedLocation  # noqa: E402
from output.channels.email import EmailOutput, build_mime_message  # noqa: E402
from output.renderers.alert.model import AlertMessage  # noqa: E402
from output.renderers.alert.project import onset_event_from_fields  # noqa: E402
from output.renderers.alert.render import render_email as render_alert_email  # noqa: E402
from output.renderers.alert.render import render_subject as render_alert_subject  # noqa: E402
from output.renderers.email import render_email  # noqa: E402
from output.renderers.comparison import render_compare_email  # noqa: E402
from output.renderers.compare_hourly_metric_ids import resolve_hourly_metrics  # noqa: E402
from output.renderers.trip_report import TripReportFormatter  # noqa: E402
from output.tokens.dto import TokenLine  # noqa: E402
from services.notification_service import NotificationService  # noqa: E402
from services.official_alerts.models import OfficialAlert  # noqa: E402
from services.radar_alert_service import send_radar_alert_email  # noqa: E402

UTC = timezone.utc
VIENNA = ZoneInfo("Europe/Vienna")
TEST_RECIPIENT = "gregor-test@henemm.com"


def _empfaenger(lang: str) -> str:
    """Nutzer ``de`` = Basispostfach, Nutzer ``en`` = Subadresse ``+en`` (#2681)."""
    return TEST_RECIPIENT.replace("@", "+en@", 1) if lang == "en" else TEST_RECIPIENT


def _test_settings(lang: str = "de") -> Settings | None:
    """Vorbild tests/tdd/test_952_onset_alert_e2e.py::_test_settings.

    Erzwingt Stalwart-Testpostfach (for_testing) + festen Test-Empfaenger,
    unabhaengig davon, was in der lokalen .env als mail_to konfiguriert ist.
    """
    settings = Settings().for_testing()
    if not settings.can_send_email():
        return None
    return settings.model_copy(update={"mail_to": _empfaenger(lang)})


# ---------------------------------------------------------------------------
# (a) Standalone amtliche Warnung -- ueber den echten Versandpfad
#     NotificationService.send_official_alert() (#1233 Slice B Redesign).
# ---------------------------------------------------------------------------
# #3628 (Scheibe S4): Soll-Einstellung der Alarm-Faelle radar, radar-compare,
# official und official-compare -- EINZIGE Quelle fuer Sende- UND Prueferseite
# (Pfad absolut oder relativ zur Repo-Wurzel). Trip- und Vergleichsname, Orte
# und Ruhezeit der Testmails stammen von hier, nie aus einer Konstante im Skript.
ALARM_SOLL_FIXTURES = {"trip": "tests/fixtures/alarm_soll/trip.json",
                       "vergleich": "tests/fixtures/alarm_soll/vergleich.json"}
ALARM_VALIDATOR = {"radar": ".claude/hooks/radar_alert_mail_validator.py",
                   "official": ".claude/hooks/official_alert_mail_validator.py"}
# Die Namen sind fest (Fixture) statt eines Lauf-Tokens (#2813 -> #3628): die
# Frische des Treffers begrenzt der Prueferaufruf ausdruecklich.
ALARM_MAX_AGE_MINUTES = 30


def _alarm_fixture(kontext: str) -> dict:
    pfad = Path(ALARM_SOLL_FIXTURES[kontext])
    pfad = pfad if pfad.is_absolute() else PROJECT_ROOT / pfad
    return json.loads(pfad.read_text(encoding="utf-8"))


def _alarm_trip() -> Trip:
    """Trip der Soll-Einstellung (nur im Speicher, nie gespeichert)."""
    konfig = _alarm_fixture("trip")
    stage = Stage(
        id="s1", name="Tag 1", date=date(2026, 7, 13),
        waypoints=[Waypoint(id="w1", name="Gate-Test-Start", lat=46.62, lon=13.68,
                             elevation_m=600)],
    )
    return Trip(id=konfig.get("id", "gate-3628-trip"), name=konfig["name"], stages=[stage],
                alert_cooldown_minutes=konfig.get("alert_cooldown_minutes"))


def _alarm_orte(konfig: dict) -> list[SavedLocation]:
    return [SavedLocation(id=o["id"], name=o["name"], lat=o.get("lat", 47.0),
                          lon=o.get("lon", 11.0), elevation_m=o.get("elevation_m", 900))
            for o in konfig["locations"]]


def alarm_pruefaufruf(pruefer: str, kontext: str, betreff: str, lang: str) -> str:
    """Fertiger Prueferaufruf (shlex-zerlegbar) mit der Soll-Fixture als ``--konfig``."""
    import shlex

    return shlex.join(["uv", "run", "python3", ALARM_VALIDATOR[pruefer],
                       "--konfig", str(ALARM_SOLL_FIXTURES[kontext]), "--kontext", kontext,
                       "--subject-contains", betreff, "--lang", lang,
                       "--max-age-minutes", str(ALARM_MAX_AGE_MINUTES)])


def _gate_gewitter() -> OfficialAlert:
    return OfficialAlert(
        source="geosphere_warn", hazard="thunderstorm", level=3,
        label="Gewitter",
        valid_from=datetime(2026, 7, 13, 15, 0, tzinfo=UTC),
        valid_to=datetime(2026, 7, 13, 21, 0, tzinfo=UTC),
        region_label="Hermagor-Pressegger See",
    )


def send_official_alert_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    # #3628: Trip aus der Soll-Einstellung (ALARM_SOLL_FIXTURES["trip"]).
    trip = _alarm_trip()
    notices = [(_gate_gewitter(), ["1"])]

    # #2681: Sprache direkt am Dienst (NotificationService(lang=...), #2671)
    # statt eines temporaeren Sprachkontos -- derselbe Versandpfad.
    ns = NotificationService(settings, f"gate-1233-official-{token}", lang=lang)
    result = ns.send_official_alert(
        trip=trip, notices=notices, effective_channels={"email"},
    )
    return bool(result.sent and "email" in result.sent_channels)


def send_official_compare_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    """#3628: amtliche Warnung eines Orts-Vergleichs ueber den echten Versandpfad
    ``send_multi_location_official_alert`` (Vergleich und Orte aus der Fixture)."""
    konfig = _alarm_fixture("vergleich")
    orte = _alarm_orte(konfig)
    ns = NotificationService(settings, f"gate-3628-official-{token}", lang=lang)
    result = ns.send_multi_location_official_alert(
        konfig["name"], orte, [(_gate_gewitter(), [orte[0].id])], {"email"})
    return bool(result.sent and "email" in result.sent_channels)


# ---------------------------------------------------------------------------
# (b) Trip-Briefing (full) mit eingebettetem #1216-WarnBlock -- ueber den
#     echten Renderer-Einstiegspunkt render_email() (segments tragen
#     official_alerts, analog test_warn_block_trip_placement.py).
# ---------------------------------------------------------------------------
# Direktstrahlung (DNI) der Briefing-Fixture -- NICHT frei gegriffen, sondern
# je Zeile aus der Bewoelkung DERSELBEN Zeile abgeleitet (Issue #1432):
#
#   dni_wm2 = round(clear_sky_dni(Ortsstunde) * (1 - cloud_total_pct/100 * 0.8))
#
# `clear_sky_dni` sind Groessenordnungen eines wolkenlosen 13.-Juli-Tages auf
# ~46.6 N in 600-1200 m (Sonnenhoechststand ~13:20 Ortszeit): vormittags noch
# im Anstieg, um die Mittagszeit am hoechsten, am spaeten Nachmittag wieder
# fallend. Der Faktor 0.8 ist die uebliche Annahme, dass Bewoelkung die
# DIREKTE Strahlung ueberproportional daempft (Diffusanteil faellt weg).
# Damit gilt zeilenweise: mehr Wolken -> weniger Direktstrahlung.
#
# Warum es diese Werte ueberhaupt braucht: ohne `dni_wm2` bleibt die
# Sonne-Spalte der Stundentabelle leer ('-'), waehrend die Sonne-Pille aus dem
# Wolken-Rueckfall gefuellt wird -- ein Widerspruch, den der Briefing-Validator
# seit #1432 zu Recht meldet. `is_day=1` gehoert dazu, weil der Emoji-Pfad
# (get_weather_emoji) DNI nur bei bekanntem Tag-Flag auswertet; alle vier
# Stunden liegen im Juli zwischen 10 und 16 Uhr Ortszeit, also am Tag.
# Issue #3228: die Rad-Etappen (SEG 2..5, s. ``RAD_ETAPPEN``) laufen am
# Nachmittag weiter (15..18 UTC = 17..20 Uhr Ortszeit, Sonne sinkt); 19 UTC
# (21 Uhr) liegt nach Sonnenuntergang (``is_day=0``, keine Direktstrahlung).
_BRIEFING_CLEAR_SKY_DNI = {8: 780.0, 10: 870.0, 12: 850.0, 14: 700.0,  # UTC-Stunde
                           15: 610.0, 16: 490.0, 17: 340.0, 18: 170.0, 19: 0.0}
_BRIEFING_CLOUD_DIRECT_DAMPING = 0.8


def _briefing_dni(hour_utc: int, cloud_pct: int) -> float:
    return round(_BRIEFING_CLEAR_SKY_DNI[hour_utc]
                 * (1.0 - cloud_pct / 100.0 * _BRIEFING_CLOUD_DIRECT_DAMPING))


def _briefing_dps() -> list[ForecastDataPoint]:
    return [
        ForecastDataPoint(
            ts=datetime(2026, 7, 13, h, 0, tzinfo=UTC),
            t2m_c=t, wind10m_kmh=w, gust_kmh=w + 8, precip_1h_mm=p,
            pop_pct=15, cloud_total_pct=c, thunder_level=ThunderLevel.NONE,
            visibility_m=20000, freezing_level_m=3000,
            is_day=1, dni_wm2=_briefing_dni(h, c),
            # Issue #3228: Wind aus SSW bei Kurs nach SO -- schwach, keine Faerbung.
            wind_direction_deg=200.0,
        )
        for h, t, w, c, p in (
            (8, 14.0, 10.0, 30, 0.0),
            (10, 17.0, 12.0, 35, 0.0),
            (12, 20.0, 14.0, 40, 0.2),
            (14, 19.0, 13.0, 38, 0.0),
        )
    ]


# ---------------------------------------------------------------------------
# Issue #3228 (Windrichtung in der Mail, Spec feat_3228_windrichtung_mail.md):
# Rad-Trip mit Ampel-Vorlage ``radtour`` (Windrichtung ``modus: gegenwind``,
# Windstaerke 20/30/45, Gegenwind 10/20/30 km/h). Vorbild der Faelle:
# tests/tdd/test_feat_3228_windrichtung_mail.py. Geometrie als Luftlinie
# Start -> Ende: Nordkurs ~5,5 km, Rundkurs ~110 m (< 300 m, keine Fahrtrichtung).
# Je Etappe: (Segment-ID, Start, Ende, Peilung fuer den Validator, Stunden),
# Stunde = (UTC-Stunde, km/h, Herkunft Grad, erwartete Stufe der Wind-Zelle).
# Erwartung (Soll ``windrichtung_soll``, hoehere Stufe aus Windstaerke und
# Gegenwind): SEG 2 Nordwind 25 -> orange (AC-1); SEG 3 Suedwind 25
# und Ostwind 25 -> gelb nur aus der Windstaerke, Nordwind 5 -> ungefaerbt
# (AC-2/AC-3); SEG 4 Rundkurs Nordwind 40 -> orange nur aus der Windstaerke,
# SEG 5 Nordkurs Nordwind 40 -> rot (AC-4).
# ---------------------------------------------------------------------------
RAD_AMPEL = {"template": "radtour"}
_NORD = ((46.60, 13.70), (46.65, 13.70))
_RUNDKURS = ((46.650, 13.70), (46.651, 13.70))
RAD_ETAPPEN = (
    (2, *_NORD, 0.0, ((14, 25.0, 0.0, "orange"), (15, 25.0, 0.0, "orange"))),
    (3, *_NORD, 0.0, ((15, 25.0, 180.0, "yellow"), (16, 25.0, 90.0, "yellow"),
                      (17, 5.0, 0.0, "green"))),
    (4, *_RUNDKURS, None, ((17, 40.0, 0.0, "orange"), (18, 40.0, 0.0, "orange"))),
    (5, *_NORD, 0.0, ((18, 40.0, 0.0, "red"), (19, 40.0, 0.0, "red"))),
)


def windrichtung_soll() -> dict:
    """Soll der Windrichtungs-Pruefung im Briefing-Validator (JSON): Ampel des
    Rad-Trips, Fahrtpeilung je Etappe (``None`` = Rundkurs) und erwartete
    Stufe der Wind-Zelle je Stunde (``wind_zellen``, Segment-ID -> Liste;
    Segment N = N-te Etappen-Stundentabelle der Mail)."""
    return {"ampel": RAD_AMPEL, "peilung": {str(sid): p for sid, _s, _e, p, _h in RAD_ETAPPEN},
            "wind_zellen": {str(sid): [st[3] for st in h] for sid, _s, _e, _p, h in RAD_ETAPPEN}}


def _rad_segment(seg_id: int, start: tuple, ende: tuple,
                 stunden: tuple) -> SegmentWeatherData:
    dps = [
        ForecastDataPoint(
            ts=datetime(2026, 7, 13, h, 0, tzinfo=UTC),
            t2m_c=18.0, wind10m_kmh=kmh, gust_kmh=kmh + 5, wind_direction_deg=deg,
            precip_1h_mm=0.0, pop_pct=10, cloud_total_pct=30,
            thunder_level=ThunderLevel.NONE, visibility_m=20000,
            freezing_level_m=3000, is_day=1 if h < 19 else 0,
            dni_wm2=_briefing_dni(h, 30),
        )
        for h, kmh, deg, _stufe in stunden
    ]
    seg = TripSegment(
        segment_id=seg_id,
        start_point=GPXPoint(lat=start[0], lon=start[1], elevation_m=1200.0),
        end_point=GPXPoint(lat=ende[0], lon=ende[1], elevation_m=1250.0),
        start_time=dps[0].ts, end_time=dps[-1].ts,
        duration_hours=float(len(dps) - 1), distance_km=6.0,
        ascent_m=50.0, descent_m=0.0,
    )
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="gate-3228-fixture", grid_res_km=1.3)
    agg = SegmentWeatherSummary(
        temp_min_c=18.0, temp_max_c=18.0, temp_avg_c=18.0,
        wind_max_kmh=max(d.wind10m_kmh for d in dps),
        gust_max_kmh=max(d.gust_kmh for d in dps), precip_sum_mm=0.0,
        cloud_avg_pct=30, humidity_avg_pct=55, thunder_level_max=ThunderLevel.NONE,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(meta=meta, data=dps),
        aggregated=agg, fetched_at=datetime.now(UTC), provider="openmeteo",
    )


def _rad_display_config():
    """Standard-Anzeige mit Vorlage ``radtour``; Windrichtung an und (Katalog-
    Standard ``scale``) als Kompass in der Wind-Zelle verschmolzen."""
    dc = build_default_display_config()
    dc.ampel = dict(RAD_AMPEL)
    for mc in dc.metrics:
        if mc.metric_id in ("wind", "wind_direction"):
            mc.enabled = True
    return dc


def build_briefing_mail(token: str, lang: str = "de") -> tuple[str, str, str]:
    """Returns (subject, html, plain)."""
    dps = _briefing_dps()
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=46.62, lon=13.68, elevation_m=600.0),
        end_point=GPXPoint(lat=46.60, lon=13.70, elevation_m=1200.0,
                            distance_from_start_km=8.0),
        start_time=dps[0].ts, end_time=dps[-1].ts,
        duration_hours=6.0, distance_km=8.0, ascent_m=600.0, descent_m=0.0,
    )
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="gate-1233-fixture", grid_res_km=1.3)
    ts = NormalizedTimeseries(meta=meta, data=dps)
    agg = SegmentWeatherSummary(
        temp_min_c=14.0, temp_max_c=20.0, temp_avg_c=17.5,
        wind_max_kmh=14.0, gust_max_kmh=22.0, precip_sum_mm=0.2,
        cloud_avg_pct=35, humidity_avg_pct=55, thunder_level_max=ThunderLevel.NONE,
    )
    alert = OfficialAlert(
        source="geosphere_warn", hazard="thunderstorm", level=2,
        label="Gewitter",
        valid_from=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
        valid_to=datetime(2026, 7, 13, 18, 0, tzinfo=UTC),
        region_label="Hermagor-Pressegger See",
    )
    seg_data = SegmentWeatherData(
        segment=seg, timeseries=ts, aggregated=agg,
        fetched_at=datetime.now(UTC), provider="openmeteo",
        official_alerts=[alert],
    )

    # Issue #3228: Rad-Trip (Vorlage radtour) -- die Stundenzeilen entstehen
    # ueber den echten Zeilenbau des Briefings (``_extract_hourly_rows`` samt
    # Gegenwind-Seitenkanal), nicht ueber eine Nachbildung im Skript.
    dc = _rad_display_config()
    segments = [seg_data] + [_rad_segment(sid, s, e, h) for sid, s, e, _p, h in RAD_ETAPPEN]
    zeilenbau = TripReportFormatter()
    zeilenbau._tz = VIENNA  # Ortszeit der Zeilen wie in format_email(tz=...)
    ampel = resolve_ampel(dc)
    seg_tables = [zeilenbau._extract_hourly_rows(s, dc, ampel=ampel) for s in segments]
    tl = TokenLine(
        trip_name=f"GATE1233 {token}", report_type="morning",
        stage_name="Etappe 1: Gate-Test-Strecke",
    )
    html, plain = render_email(
        tl, segments=segments, seg_tables=seg_tables,
        display_config=dc, tz=VIENNA, friendly_keys=set(),
        email_format="full", lang=lang,
        compact_summary="Wechselhaft mit einzelnen Gewittern am Nachmittag.",
        stage_name="Etappe 1: Gate-Test-Strecke",
        stage_stats={"distance_km": 8.0, "ascent_m": 600.0, "descent_m": 0.0,
                     "max_elevation_m": 1200.0},
        sent_at=datetime.now(UTC),
    )
    subject = f"[GATE1233 {token}] Etappe 1 Morgen-Briefing"
    return subject, html, plain


def send_briefing_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    subject, html, plain = build_briefing_mail(token, lang)
    EmailOutput(settings).send(
        subject=subject, body=html, plain_text_body=plain,
        mail_type="trip-briefing", mail_format="full", lang=lang,
    )
    return True


# ---------------------------------------------------------------------------
# (c) Orts-Vergleich mit eingebettetem #1216-WarnBlock -- ueber den echten
#     Renderer-Einstiegspunkt render_compare_email() (analog
#     test_warn_block_compare_banner.py).
# ---------------------------------------------------------------------------
# Issue #1378: die Vergleichs-Mail beschriftet ihre Stundenzeilen in ORTSZEIT.
# Die drei Fixture-Orte unten liegen alle in Europe/Vienna (lat/lon 47.0/11.0,
# 47.2/11.3, 46.8/10.8), das Fixture-Datum 13.07. faellt in die Sommerzeit --
# also UTC+2. Damit die Mail die vom Pflicht-Validator geforderten Ortsstunden
# 09..16 zeigt, muessen die Rohpunkte bei 07:00..14:00 UTC liegen. Vorher
# setzte diese Fixture Rohstunde und angezeigte Stunde stillschweigend gleich
# -- eine Kombination, die es real nur an einem Ort IN UTC gibt; vor #1378 fiel
# sie nicht auf, weil die Mail die Rohstunde anschrieb.
_VIENNA_SUMMER_OFFSET_H = 2


def _compare_hourly_data(base_temp: float, wind_kmh: float = 12.0,
                         wind_deg: float = 270.0) -> list[ForecastDataPoint]:
    # Die Schleife laeuft ueber die ANGEZEIGTEN Ortsstunden 09..16; der
    # Zeitstempel wird daraus zurueckgerechnet. So steht die Absicht im Code,
    # statt dass ein roher Stundenbereich stillschweigend die Anzeige bestimmt.
    return [
        ForecastDataPoint(
            ts=datetime(2026, 7, 13, local_h - _VIENNA_SUMMER_OFFSET_H, 0, tzinfo=UTC),
            # Temperaturverlauf haengt bewusst an der ORTSSTUNDE: 09 Uhr
            # Ortszeit = base_temp, danach +0.6 K je Stunde bis 16 Uhr. Die in
            # der Mail sichtbaren Werte bleiben damit exakt dieselben wie vor
            # #1378 (Plausibilitaets-Pruefung des Validators, Tagesmaximum
            # base_temp + 4.2 K passt weiter zu `temp_max` der Ortszeile).
            t2m_c=base_temp + (local_h - 9) * 0.6, wind10m_kmh=wind_kmh,
            gust_kmh=wind_kmh + 8.0, wind_direction_deg=wind_deg,
            wind_chill_c=base_temp + (local_h - 9) * 0.6 - 1.0,
            precip_1h_mm=0.0, pop_pct=10, uv_index=4.0,
            thunder_level=ThunderLevel.NONE, visibility_m=20000,
        )
        for local_h in range(9, 17)
    ]


# Issue #3228 (Spec feat_3228_windrichtung_mail.md, AC-5): Ortsvergleich mit
# markiertem Sektor N (Grenzen 10/20/40 km/h) auf Vorlage „allgemein" (Wind
# 30/50/70). Gatehausen Nord: 30 km/h aus N -> Windrichtungs-Zelle orange,
# Wind-Zelle orange statt gelb; Gatehausen Mitte: 30 km/h aus S -> ungefaerbt
# bzw. nur Windstaerke gelb; Gatehausen Sued: 12 km/h aus W -> ungefaerbt.
# Vorbild: tests/tdd/test_feat_3228_windrichtung_mail_compare.py.
COMPARE_AMPEL = {"template": "allgemein", "metrics": {"wind_direction": {
    "enabled": True, "modus": "sektoren", "sektoren": ["N"],
    "upper": {"yellow": 10, "orange": 20, "red": 40}}}}
#: Erwartete Stufe je Ort: (Windrichtungs-Zeile der Vergleichstabelle,
#: Wind-Zelle des Stundenverlaufs, jede Stunde).
COMPARE_WIND_STUFEN = {"Gatehausen Nord": ("orange", "orange"),
                       "Gatehausen Mitte": ("green", "yellow"),
                       "Gatehausen Sued": ("green", "green")}


def compare_windrichtung_soll() -> dict:
    """Soll der Windrichtungs-Pruefung im Vergleichs-Validator (JSON):
    ``orte`` = Ortsname -> [Stufe Windrichtungs-Zeile, Stufe Wind je Stunde]."""
    return {"ampel": COMPARE_AMPEL, "orte": {n: list(s) for n, s in COMPARE_WIND_STUFEN.items()}}


def build_compare_mime(token: str, lang: str = "de") -> bytes:
    """#3503: Compare-Gate-Mail als fertige MIME-Bytes (fuer den lokalen
    Render-Nachweis im renderer_mail_gate, ohne Produkt-Import im Hook)."""
    subject, html, plain = build_compare_mail(token, lang=lang)
    msg = build_mime_message(
        subject, html, "gate@lokal.invalid", "gate@lokal.invalid", None, True,
        plain, mail_type="compare", mail_format="full", lang=lang,
    )
    return msg.as_bytes()


def build_compare_mail(token: str, lang: str = "de") -> tuple[str, str, str]:
    """Returns (subject, html, plain)."""
    loc1 = SavedLocation(id=f"gate-loc-1-{token}", name="Gatehausen Nord", lat=47.0, lon=11.0,
                          elevation_m=1200)
    loc2 = SavedLocation(id=f"gate-loc-2-{token}", name="Gatehausen Mitte", lat=47.2, lon=11.3,
                          elevation_m=900)
    loc3 = SavedLocation(id=f"gate-loc-3-{token}", name="Gatehausen Sued", lat=46.8, lon=10.8,
                          elevation_m=1500)

    alert = OfficialAlert(
        source="geosphere_warn", hazard="extreme_heat", level=2,
        label="Hitze",
        valid_from=datetime(2026, 7, 13, 0, 0, tzinfo=UTC),
        valid_to=datetime(2026, 7, 13, 23, 59, tzinfo=UTC),
        region_label="Gatehausen Nord",
    )

    results = [
        LocationResult(
            location=loc1, score=0, temp_max=24.0, wind_max=30.0,
            sunny_hours=6, cloud_avg=30, wind_direction_avg=0,
            hourly_data=_compare_hourly_data(20.0, 30.0, 0.0),
            official_alerts=[alert],
        ),
        LocationResult(
            location=loc2, score=0, temp_max=22.0, wind_max=30.0,
            sunny_hours=5, cloud_avg=40, wind_direction_avg=180,
            hourly_data=_compare_hourly_data(18.0, 30.0, 180.0),
        ),
        LocationResult(
            location=loc3, score=0, temp_max=19.0, wind_max=18.0,
            sunny_hours=4, cloud_avg=55, wind_direction_avg=270,
            hourly_data=_compare_hourly_data(15.0),
        ),
    ]
    result = ComparisonResult(
        locations=results, time_window=(9, 16), target_date=date(2026, 7, 13),
    )
    html, plain = render_compare_email(
        result, profile=ActivityProfile.ALLGEMEIN,
        preset_name=f"GATE1233 Compare {token}", lang=lang,
        # Issue #3228: Windrichtung als Kompass in der Wind-Zelle des
        # Stundenverlaufs (Merge), zusaetzlich zur Vorgabe-Auswahl.
        hourly_metrics=[*resolve_hourly_metrics(None), "wind_direction_deg"],
        # Issue #2792 S1c-4b: ``preset`` ist Pflicht. Die Gate-Testmail hat
        # kein Abo -- Vorlage „allgemein" (#3228: plus Sektor N);
        # ``schedule: manual`` haelt den Fuss „Naechster Versand" wie bisher bei „–".
        preset={"schedule": "manual", "display_config": {"ampel": COMPARE_AMPEL}},
    )
    subject = f"[GATE1233 {token}] Orts-Vergleich"
    return subject, html, plain


def send_compare_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    subject, html, plain = build_compare_mail(token, lang)
    EmailOutput(settings).send(
        subject=subject, body=html, plain_text_body=plain,
        mail_type="compare", mail_format="full", lang=lang,
    )
    return True


# ---------------------------------------------------------------------------
# (d) Radar-Onset-Alarm (#830 / Herkunfts-Footer #1241) -- ueber den echten
#     Versandpfad services.radar_alert_service.send_radar_alert_email().
#     Synthetische OnsetEvent-Fixture ueber den EINEN Baustein
#     onset_event_from_fields() (project.py, Issue #2982) bzw. tests/tdd zu
#     Onset-Alerts. Marker-Header
#     X-GZ-Mail-Type: radar-alert. Erfuellt die Validator-Checks P-1..P-4
#     (Segment-/km-Label, Onset-Zeit HH:MM, Intensitaet, Cooldown-Hinweis).
# ---------------------------------------------------------------------------
def build_radar_alert_message(token: str, lang: str = "de") -> AlertMessage:
    """#3628: Trip-Name und Ruhezeit aus der Soll-Einstellung; die Ruhezeit
    entsteht ueber den echten Baustein ``_cooldown_display(trip)``."""
    from services.radar_alert_service import _cooldown_display

    trip = _alarm_trip()
    onset = onset_event_from_fields(SimpleNamespace(
        onset_minutes=25,
        onset_time="14:30",
        km_from=0.0,
        km_to=8.0,
        is_convective=False,
        intensity_label="Leichter Regen",
        source_label="Radar (DWD)",
        briefing_context=None,
        # Issue #1744 A1: OHNE Kennung faellt die Ortsangabe auf "km 0–8"
        # zurueck -- die Nachweis-Mail zeigte dann genau das Format, das der
        # Produktivpfad seit #1744 NICHT mehr sendet, und der Validator-Lauf
        # bestaetigte eine Darstellung, die es nicht mehr gibt.
        # BEWUSST der Ziel-Sonderfall: das ist der Fall aus AC-1 ("🏁 Ziel"
        # statt "km 8–8"), also genau die Darstellung, um die es in #1744 geht.
        # Bis zur Waechter-Erweiterung (50a7d968) beanstandete P-1 diese
        # korrekte Mail -- die Luecke ist gefixt und durch
        # tests/tdd/test_radar_alert_validator_location_forms.py abgesichert.
        segment_id="Ziel",
    ))
    return AlertMessage(
        trip_short=trip.name,
        stand_at="13:05",
        events=(onset,),
        source="Radar (DWD)",
        cooldown_display=_cooldown_display(trip, lang=lang),
        ampel=resolve_ampel(trip),  # Issue #2792 S1c-1: Pflichtfeld der Nachricht
    )


def send_radar_alert_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    msg = build_radar_alert_message(token, lang)
    if lang == "de":
        send_radar_alert_email(settings, msg)
        return True
    # #2681: send_radar_alert_email kennt keine Sprache; derselbe Renderer
    # (render_subject/render_email) mit lang, Versand ueber EmailOutput.
    html, plain = render_alert_email(msg, lang=lang)
    EmailOutput(settings).send(
        subject=render_alert_subject(msg, lang=lang), body=html,
        plain_text_body=plain, mail_type="radar-alert", lang=lang,
    )
    return True


# ---------------------------------------------------------------------------
# (e) Ortsvergleich-Radar-Alarm (#2902) -- 1 Ort und 2 Orte ueber den echten
#     Versandpfad NotificationService.send_multi_location_radar_alert. #3628:
#     Orte und Ruhezeit aus der Soll-Einstellung ALARM_SOLL_FIXTURES["vergleich"],
#     Ruhezeit ueber den echten Baustein ``_format_cooldown_display``.
# ---------------------------------------------------------------------------
def radar_compare_gruppen() -> list[list[SavedLocation]]:
    """Orte je Mail: erst der erste Ort allein, dann die ersten zwei."""
    orte = _alarm_orte(_alarm_fixture("vergleich"))
    return [orte[:1], orte[:2]]


def send_radar_compare_mails(settings: Settings, token: str, lang: str = "de") -> bool:
    from services.compare_radar_alert import _format_cooldown_display
    from services.radar_service import NowcastResult

    konfig = _alarm_fixture("vergleich")
    ns = NotificationService(settings, f"gate-3628-radar-{token}", lang=lang)
    ok = True
    for orte in radar_compare_gruppen():
        entities = [(o.name, o, NowcastResult(onset_minutes=10 + 5 * i,
                                              intensity_label="Leichter Regen",
                                              source="Radar (DWD)"))
                    for i, o in enumerate(orte)]
        result = ns.send_multi_location_radar_alert(
            entities, {"email"}, stand_at="13:05", preset=konfig,
            cooldown_display=_format_cooldown_display(konfig["alert_cooldown_minutes"],
                                                      lang=lang))
        ok = ok and bool(result.sent and "email" in result.sent_channels)
    return ok


def alarm_pruefaufrufe(fall: str, lang: str) -> list[str]:
    """#3628: je gesendeter Mail des Falls ein Prueferaufruf; ``--subject-contains``
    ist die Betreff-Klammer (Trip-, Vergleichs- bzw. Ortsnamen der Fixture)."""
    if fall == "radar-compare":
        return [alarm_pruefaufruf("radar", "vergleich",
                                  "[" + ", ".join(o.name for o in orte) + "]", lang)
                for orte in radar_compare_gruppen()]
    kontext = "vergleich" if fall.endswith("-compare") else "trip"
    return [alarm_pruefaufruf(fall.split("-")[0], kontext,
                              f"[{_alarm_fixture(kontext)['name']}]", lang)]


# ---------------------------------------------------------------------------
# (f) Abweichungs-Alarm Trip + Orts-Vergleich (#3626) -- ueber den echten
#     Versandpfad NotificationService.send_deviation_alert bzw.
#     send_multi_location_deviation_alert. Soll-Einstellung ausschliesslich aus
#     den Fixtures tests/fixtures/deviation_gate/*.json (Sende- UND Prueferseite);
#     Wetterreihe synthetisch wie tests/helpers/gen_deviation_alert_fixtures.py.
#     #3692: danach je eine Schwellen-Mail Trip/Vergleich (Ereignisse wie der
#     Test-Alarm #3441, ohne Ampel-Art), damit der Kern-Test den Schwellen-Aufbau
#     der Staging-Mail mitprueft.
# ---------------------------------------------------------------------------
DEVIATION_FIXTURES = {"trip": "tests/fixtures/deviation_gate/trip.json",
                      "vergleich": "tests/fixtures/deviation_gate/vergleich.json",
                      # #3692: Schwellen-Variante (Test-Alarm #3441, ohne Ampel-Art)
                      "trip-schwelle": "tests/fixtures/deviation_gate/trip_schwelle.json",
                      "vergleich-schwelle": "tests/fixtures/deviation_gate/vergleich_schwelle.json"}
DEVIATION_VALIDATOR = ".claude/hooks/deviation_alert_mail_validator.py"
# #3708: Fall-Praefix im Betreff -- Trip-Name (= Fixture-Name) bzw. Ortsnamen des Vergleichs.
# Einzige Quelle fuer Sendefunktionen UND den Betreff-Filter des Pruefaufrufs.
DEVIATION_PRAEFIX = {"trip": "GATE3626", "vergleich": "GATE3626",
                     "trip-schwelle": "GATE3692", "vergleich-schwelle": "GATE3692"}
_DEV_TAG = (2026, 10, 29)
_DEV_STUNDEN = range(6, 17)
_DEV_ALT = {"gust_kmh": {h: 30.0 + (h % 3) for h in _DEV_STUNDEN},
            "precip_1h_mm": {h: 0.2 for h in _DEV_STUNDEN},
            "t2m_c": {h: 5.0 for h in _DEV_STUNDEN}}
_DEV_NEU = {"gust_kmh": {6: 31, 7: 52, 8: 53, 9: 40, 10: 54, 11: 55, 12: 41, 13: 56, 14: 57,
                         15: 38, 16: 31},
            "precip_1h_mm": {6: 0.2, 7: 0.2, 8: 0.4, 9: 1.6, 10: 2.4, 11: 1.8, 12: 0.2, 13: 0.2,
                             14: 0.2, 15: 0.2, 16: 0.2},
            "t2m_c": {6: 3.0, 7: -1.0, 8: -4.0, 9: -2.0, 10: 1.0, 11: 4.0, 12: 6.0, 13: 7.0,
                      14: 7.0, 15: 6.0, 16: 5.0}}
_DEV_SPITZE = {"gust_max_kmh": 14, "precip_sum_mm": 10, "temp_min_c": 8}  # UTC-Stunde


def _dev_fixture(kontext: str) -> dict:
    return json.loads((PROJECT_ROOT / DEVIATION_FIXTURES[kontext]).read_text(encoding="utf-8"))


def _dev_segment(werte: dict) -> SegmentWeatherData:
    utc = [datetime(*_DEV_TAG, h, 0, tzinfo=UTC) for h in _DEV_STUNDEN]
    dps = [ForecastDataPoint(ts=ts, wind10m_kmh=18.0, pop_pct=60, cloud_total_pct=70,
                             thunder_level=ThunderLevel.NONE, wind_chill_c=12.0,
                             visibility_m=20000.0, wmo_code=61, is_day=1,
                             **{k: float(v[ts.hour]) for k, v in werte.items()}) for ts in utc]
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=42.20, lon=9.05, elevation_m=400.0, distance_from_start_km=0.0),
        end_point=GPXPoint(lat=42.25, lon=9.09, elevation_m=1200.0, distance_from_start_km=8.0),
        start_time=utc[0], end_time=utc[-1], duration_hours=10.0, distance_km=8.0,
        ascent_m=800.0, descent_m=0.0,
    )
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="gate-3626-fixture", grid_res_km=1.3)
    agg = SegmentWeatherSummary(gust_max_kmh=max(werte["gust_kmh"].values()),
                                precip_sum_mm=round(sum(werte["precip_1h_mm"].values()), 1),
                                temp_min_c=min(werte["t2m_c"].values()),
                                temp_max_c=max(werte["t2m_c"].values()))
    return SegmentWeatherData(segment=seg, timeseries=NormalizedTimeseries(meta=meta, data=dps),
                              aggregated=agg, fetched_at=utc[0], provider="openmeteo")


def _dev_changes(ampel: dict, alt, neu, sid: str, felder) -> list:
    """Ampel-Ereignisse ueber den Baustein des echten Alarmpfads (ampel_alarm)."""
    from services import ampel_alarm

    changes = []
    for name in felder:
        feld = next(f for f in ampel_alarm.AMPEL_FELDER if f.field == name)
        ab = ampel_alarm._ALARM_AB_RANG[ampel["metrics"][feld.catalog_id]["alarm_ab"]]
        ch = ampel_alarm._ereignis(feld, ampel, ab, ampel_alarm._werte(alt, feld, None),
                                   ampel_alarm._werte(neu, feld, None), sid)
        if ch is not None:
            ch.occurred_at = datetime(*_DEV_TAG, _DEV_SPITZE[name], 0, tzinfo=UTC)
            changes.append(ch)
    return changes


def send_deviation_trip_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    from app.loader import load_trip_from_dict

    konfig = _dev_fixture("trip")
    trip = load_trip_from_dict({**konfig, "name": f"{DEVIATION_PRAEFIX['trip']} {token}"})
    alt, neu = _dev_segment(_DEV_ALT), _dev_segment(_DEV_NEU)
    changes = _dev_changes(resolve_ampel(trip), alt, neu, "1", _DEV_SPITZE)
    ns = NotificationService(settings, f"gate-3626-{token}", lang=lang)
    result = ns.send_deviation_alert(trip, [neu], changes, {"email"}, anchor_weather=[alt])
    return bool(result.sent and "email" in result.sent_channels)


def _dev_punkt(name: str, seg: SegmentWeatherData, lat: float, lon: float):
    from services.point_weather import PointWeatherData

    return PointWeatherData(id=name, name=name, lat=lat, lon=lon, timeseries=seg.timeseries,
                            aggregated=seg.aggregated, fetched_at=seg.fetched_at,
                            provider="openmeteo")


def send_deviation_compare_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    preset = _dev_fixture("vergleich")
    ampel = resolve_ampel(preset)
    alt_w = {**_DEV_ALT}
    neu_w = {**_DEV_NEU, "t2m_c": _DEV_ALT["t2m_c"]}
    entities, anker = [], {}
    for i, (lat, lon) in enumerate(((47.27, 11.39), (46.83, 12.77)), start=1):
        name = f"{DEVIATION_PRAEFIX['vergleich']} {token} Ort {i}"
        alt, neu = _dev_segment(alt_w), _dev_segment(neu_w)
        changes = _dev_changes(ampel, alt, neu, name, ("gust_max_kmh", "precip_sum_mm"))
        entities.append((name, [_dev_punkt(name, neu, lat, lon)], changes))
        anker[name] = _dev_punkt(name, alt, lat, lon)
    ns = NotificationService(settings, f"gate-3626-{token}", lang=lang)
    result = ns.send_multi_location_deviation_alert(
        entities, {"email"}, anchor_points=anker, preset=preset, tz=VIENNA)
    return bool(result.sent and "email" in result.sent_channels)


def _schwellen_beispiele(subscription, segment_id: str = "") -> list:
    """Schwellen-Ereignisse wie der Test-Alarm (#3441/#3462): je aktiver Regel bzw.
    Alarm-Metrik eine Aenderung mit |neu - alt| = 1,2 x Schwelle, ohne Ampel-Art."""
    from services.alert_test_service import AlertTestService

    return AlertTestService("gate-3692", Settings().for_testing()).beispiel_aenderungen(
        subscription, segment_id)


def send_deviation_trip_schwelle_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    """#3692: Trip-Alarm mit einem Schwellen-Ereignis aus ``alert_rules`` (Einzel-Karte)."""
    from app.loader import load_trip_from_dict

    konfig = _dev_fixture("trip-schwelle")
    trip = load_trip_from_dict({**konfig,
                                "name": f"{DEVIATION_PRAEFIX['trip-schwelle']} {token}"})
    alt, neu = _dev_segment(_DEV_ALT), _dev_segment(_DEV_NEU)
    changes = _schwellen_beispiele(trip, "1")
    ns = NotificationService(settings, f"gate-3692-{token}", lang=lang)
    result = ns.send_deviation_alert(trip, [neu], changes, {"email"}, anchor_weather=[alt],
                                     test=True)
    return bool(result.sent and "email" in result.sent_channels)


def send_deviation_compare_schwelle_mail(settings: Settings, token: str, lang: str = "de") -> bool:
    """#3692: Orts-Vergleich mit Schwellen-Ereignissen aus ``metric_alert_levels``."""
    preset = _dev_fixture("vergleich-schwelle")
    changes = _schwellen_beispiele(preset)
    entities, anker = [], {}
    for i, (lat, lon) in enumerate(((47.27, 11.39), (46.83, 12.77)), start=1):
        name = f"{DEVIATION_PRAEFIX['vergleich-schwelle']} {token} Ort {i}"
        alt, neu = _dev_segment(_DEV_ALT), _dev_segment(_DEV_NEU)
        entities.append((name, [_dev_punkt(name, neu, lat, lon)], changes))
        anker[name] = _dev_punkt(name, alt, lat, lon)
    ns = NotificationService(settings, f"gate-3692-{token}", lang=lang)
    result = ns.send_multi_location_deviation_alert(
        entities, {"email"}, anchor_points=anker, preset=preset, tz=VIENNA, test=True)
    return bool(result.sent and "email" in result.sent_channels)


def deviation_betreff_filter(fall: str, token: str) -> str:
    """#3708: Betreff-Filter, der genau die Mail dieses Falls trifft. Alle vier Mails tragen
    denselben Token, der Pruefer nimmt die neueste passende Mail. Trip: ``[<P> <token>]`` (die
    schliessende Klammer schliesst den Vergleich gleichen Praefixes aus); Vergleich:
    ``<P> <token> Ort`` (Ortsnamen der Sendefunktion)."""
    praefix = DEVIATION_PRAEFIX[fall]
    if fall.split("-")[0] == "trip":
        return f"[{praefix} {token}]"
    return f"{praefix} {token} Ort"


def deviation_pruefaufruf(fall: str, token: str, lang: str) -> str:
    """Fertiger Prueferaufruf (shlex-zerlegbar) mit Fixture als Soll; ``fall`` ist
    ``trip``/``vergleich`` oder deren Schwellen-Variante ``*-schwelle`` (#3692)."""
    import shlex

    kontext = fall.split("-")[0]
    return shlex.join(["uv", "run", "python3", DEVIATION_VALIDATOR,
                       "--konfig", DEVIATION_FIXTURES[fall], "--kontext", kontext,
                       "--subject-contains", deviation_betreff_filter(fall, token),
                       "--lang", lang])


def send_deviation_mails(settings: Settings, token: str, lang: str = "de") -> bool:
    """Reihenfolge: Trip-Ampel, Vergleich-Ampel, Trip-Schwelle, Vergleich-Schwelle (#3692)."""
    ok = True
    for fall, senden in (("trip", send_deviation_trip_mail),
                         ("vergleich", send_deviation_compare_mail),
                         ("trip-schwelle", send_deviation_trip_schwelle_mail),
                         ("vergleich-schwelle", send_deviation_compare_schwelle_mail)):
        sent = senden(settings, token, lang)
        print(f"(f) Abweichungs-Alarm {fall} gesendet: {sent}")
        print(f"    Pruefaufruf: {deviation_pruefaufruf(fall, token, lang)}")
        ok = ok and sent
    return ok


def _herkunfts_abbruch(lang: str, herkunft) -> str | None:
    """#2813: Meldung, wenn ``--lang en`` hier nie an ``+en@`` ankaeme, sonst None.

    Die Herkunftssperre #1476 (``EmailOutput``) schreibt das To jeder Mail aus
    einer Nicht-Prod/Staging-Herkunft auf die Basisadresse um. Statt still
    umgeschrieben zu senden und "gesendet" zu melden, bricht das Skript ab.
    """
    if lang != "en" or herkunft(PROJECT_ROOT) in ("production", "staging"):
        return None
    return ("ABBRUCH: --lang en ist aus diesem Checkout nicht moeglich. "
            "Grund: Herkunftssperre #1476 -- jede Mail aus einem Worktree/Klon "
            f"wird auf {TEST_RECIPIENT} umgeschrieben, die Subadresse +en "
            "kaeme nie an. Abhilfe: aus /home/hem/gregor_zwanzig_staging senden "
            "(cd /home/hem/gregor_zwanzig_staging && uv run python3 "
            "scripts/send_gate_test_mails.py --lang en ...).")


_ALARM_FAELLE = (  # (--only, Ausgabe, Sendefunktion); Reihenfolge der Ausgabe
    ("official", "(a) Standalone amtliche Warnung", send_official_alert_mail),
    ("official-compare", "(a2) Amtliche Warnung Orts-Vergleich", send_official_compare_mail),
    ("radar", "(d) Radar-Onset-Alarm", send_radar_alert_mail),
    ("radar-compare", "(e) Ortsvergleich-Radar-Alarm (1 Ort + 2 Orte)", send_radar_compare_mails),
)


def _sende_alarm_faelle(targets: list[str], settings: Settings, token: str, lang: str) -> bool:
    """Alarm-Faelle aus der Soll-Einstellung (#3628); je Mail der fertige Prueferaufruf."""
    ok = True
    for fall, titel, senden in _ALARM_FAELLE:
        if fall not in targets:
            continue
        sent = senden(settings, token, lang)
        print(f"{titel} gesendet: {sent}")
        for aufruf in alarm_pruefaufrufe(fall, lang):
            print(f"    Pruefaufruf: {aufruf}")
        ok = ok and sent
    return ok


def main(argv: list[str] | None = None, herkunft=classify_origin) -> int:
    """``herkunft``: Klassifikation der Checkout-Wurzel (Test-Seam, #2813)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        choices=["official", "official-compare", "briefing", "compare", "radar",
                 "radar-compare", "deviation"],
        default=None,
        help="Nur einen der Mail-Pfade senden (default: official/briefing/compare).",
    )
    parser.add_argument("--lang", choices=["de", "en"], default="de",
                        help="Sprache der Mails; en an die Subadresse +en (#2681).")
    args = parser.parse_args(argv)
    lang = args.lang

    abbruch = _herkunfts_abbruch(lang, herkunft)
    if abbruch:
        print(abbruch, file=sys.stderr)
        return 3

    settings = _test_settings(lang)
    if settings is None:
        print("SMTP-Testpfad nicht konfiguriert (GZ_TEST_SMTP_USER/PASS fehlen) "
              "-- kann nicht senden.", file=sys.stderr)
        return 2

    token = uuid.uuid4().hex[:8]
    print(f"Token fuer diesen Lauf: {token}")

    targets = [args.only] if args.only else ["official", "briefing", "compare"]

    ok = _sende_alarm_faelle(targets, settings, token, lang)
    if "briefing" in targets:
        sent = send_briefing_mail(settings, token, lang)
        print(f"(b) Trip-Briefing (full) + WarnBlock gesendet: {sent}")
        # Issue #3228: Soll der Windrichtungs-Pruefung fuer den Validator.
        print(f"    Soll Windrichtung: {json.dumps(windrichtung_soll())}")
        ok = ok and sent
    if "compare" in targets:
        sent = send_compare_mail(settings, token, lang)
        print(f"(c) Orts-Vergleich + WarnBlock gesendet: {sent}")
        print(f"    Soll Windrichtung: {json.dumps(compare_windrichtung_soll())}")
        ok = ok and sent
    if "deviation" in targets:  # #3626: nur mit --only deviation, nie im Standardlauf
        ok = send_deviation_mails(settings, token, lang) and ok

    print(f"An: {_empfaenger(lang)} -- Sprache: {lang} -- Token: {token}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
