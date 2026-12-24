"""TDD RED — Issue #16, AC-4 bis AC-14: Nacht-Gewitter-Warnung je Etappe.

SPEC: docs/specs/modules/feat_16_nacht_ueberwachen.md

Echte Dienste, echte Zustandsdateien, echte Renderer; ersetzt wird nur die
Netz-Naht: ein deterministischer Wetteranbieter (``_NachtAnbieter``, echte
Klasse mit echter Implementierung, zaehlt seine Abrufe) und die Mail-Senke.
Die Uhr wird als Parameter uebergeben (``check_night_thunder(trip, now_utc)``);
nur der Verdrahtungstest laeuft ueber ``check_all_trips()`` mit der echten Uhr.

Sollwerte entstehen unabhaengig vom Pruefling: das Fensterende (06:00
Ortszeit des Folgetags) wird hier aus den Koordinaten selbst gerechnet
(``tz_for_coords``), nicht aus ``trip_alert_night``.
"""
from __future__ import annotations

import email as email_mod
import json
import logging
import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.loader import get_data_dir
from app.models import (
    ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries, Provider,
    ThunderLevel, UnifiedWeatherDisplayConfig,
)
from app.trip import Stage, Trip, Waypoint
from services.trip_segments import convert_trip_to_segments
from utils.timezone import tz_for_coords

from tests.helpers.alert_log_fixtures import settings_email_only
from tests.helpers.kanal_fake_transporte import KanalRig, kanal_auswahl, premium_profil_schreiben

WIEN = (47.0, 11.0)        # Europe/Vienna
ISLAND = (64.13, -21.90)   # Atlantic/Reykjavik (UTC+0)
TAG = date(2026, 8, 12)    # Sommer: Wien UTC+2

_zaehler = {"n": 0}


@pytest.fixture(autouse=True)
def _frischer_rohdaten_cache():
    """Der Rohdaten-Cache ist prozessweit; jeder Test startet leer."""
    from services.weather_cache import get_shared_weather_cache

    get_shared_weather_cache().clear()
    yield
    get_shared_weather_cache().clear()


def _eindeutiger_versatz() -> float:
    """Eigener Ort je Test: der Rohdaten-Cache haengt am Ort, ein zweiter Test
    mit anderem Gewitterprofil darf nicht den Cache des ersten lesen."""
    _zaehler["n"] += 1
    return _zaehler["n"] * 0.013


class _NachtAnbieter:
    """Deterministischer Wetteranbieter: Gewitterstufe je UTC-Stunde."""

    name = "openmeteo"

    def __init__(self, stufen: dict[datetime, ThunderLevel] | None = None, *, fehler: bool = False):
        self.stufen = stufen or {}
        self.fehler = fehler
        self.abrufe = 0

    def fetch_forecast(self, location, start=None, end=None, enrich_ensemble=True, enrich_snow=True):
        self.abrufe += 1
        if self.fehler:
            raise RuntimeError("Anbieter ausgefallen (Test)")
        beginn = start.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
        punkte, t = [], beginn
        while t <= end + timedelta(hours=1):
            punkte.append(ForecastDataPoint(
                ts=t, t2m_c=14.0, wind10m_kmh=8.0, gust_kmh=15.0, precip_1h_mm=0.0,
                thunder_level=self.stufen.get(t, ThunderLevel.NONE), cloud_total_pct=40,
            ))
            t += timedelta(hours=1)
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.0)
        return NormalizedTimeseries(meta=meta, data=punkte)


def _uid(tag: str) -> str:
    uid = f"tdd-16-{tag}-{uuid.uuid4().hex[:6]}"
    pfad = get_data_dir(uid) / "user.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps({"id": uid, "tier": "premium", "language": "de"}))
    return uid


def _trip(trip_id, *, ort=WIEN, wach=("S2",), level=None, alarm_ab=None, quiet=None, versatz=None,
          stages=None) -> Trip:
    """``level``: gespeicherte alte Gewitter-Stufe, ``alarm_ab``: „Alarm ab" fuer
    Gewitter; beide wirken seit #3961 nicht auf die Nacht-Warnung."""
    v = _eindeutiger_versatz() if versatz is None else versatz
    lat, lon = ort[0] + v, ort[1]

    def etappe(i: int) -> Stage:
        return Stage(
            id=f"S{i}", name=f"Tag {i}", date=TAG + timedelta(days=i - 1),
            start_time=time(8, 0),
            waypoints=[
                Waypoint(id=f"A{i}", name="Start", lat=lat, lon=lon, elevation_m=1000.0),
                Waypoint(id=f"B{i}", name="Ziel", lat=lat + 0.05, lon=lon + 0.05, elevation_m=1400.0),
            ],
            night_watch=True if f"S{i}" in wach else None,
        )

    trip = Trip(
        id=trip_id, name="Nacht-Trip", stages=stages or [etappe(1), etappe(2), etappe(3)],
        official_warnings=None, corridors=[],
        display_config=UnifiedWeatherDisplayConfig(
            trip_id=trip_id, metrics=[MetricConfig(metric_id="thunder", enabled=True)],
            metric_alert_levels={"thunder_level": level} if level else None,
            ampel={"template": "allgemein", "metrics": {"thunder": {"alarm_ab": alarm_ab}}}
            if alarm_ab else None,
        ),
    )
    trip.alert_channels = kanal_auswahl("email")
    trip.alert_cooldown_minutes = 0
    trip.official_alert_triggers_enabled = False
    if quiet:
        trip.alert_quiet_from, trip.alert_quiet_to = quiet
    return trip


def _zone(trip: Trip) -> ZoneInfo:
    wp = trip.stages[0].waypoints[0]
    return tz_for_coords(wp.lat, wp.lon)


def _ankunft_utc(trip: Trip, stage_id: str = "S2") -> datetime:
    stage = next(s for s in trip.stages if s.id == stage_id)
    return convert_trip_to_segments(trip, stage.date)[-1].end_time


def _ortszeit(trip: Trip, stage_id: str, stunde: int, tage: int = 0, minute: int = 0) -> datetime:
    """UTC-Zeitpunkt `stunde:minute` Ortszeit, `tage` nach dem Ankunftstag der Etappe."""
    zone = _zone(trip)
    tag = _ankunft_utc(trip, stage_id).astimezone(zone).date() + timedelta(days=tage)
    return datetime.combine(tag, time(stunde, minute), tzinfo=zone).astimezone(timezone.utc)


def _dienst(uid: str, anbieter: _NachtAnbieter, senke: list, **kw):
    from services.trip_alert import TripAlertService

    dienst = TripAlertService(
        settings=kw.pop("settings", settings_email_only()), throttle_hours=2, user_id=uid,
        mail_sink=lambda *a, **k: senke.append((a, k)), **kw,
    )
    dienst._night_provider = anbieter
    return dienst


def _gewitter(trip: Trip, *, stunde: int, stufe=ThunderLevel.HIGH, tage: int = 1, stage_id="S2"):
    return {_ortszeit(trip, stage_id, stunde, tage): stufe}


def _text(senke: list) -> str:
    (a, k) = senke[-1]
    return " ".join(str(x) for x in list(a) + list(k.values()))


def _alert_log(uid: str) -> list:
    pfad = get_data_dir(uid) / "alert_log.json"
    if not pfad.exists():
        return []
    roh = json.loads(pfad.read_text())
    return list(roh.get("entries", []) + roh.get("not_delivered", [])) if isinstance(roh, dict) else list(roh)


# ═══ AC-4: genau eine Warnung, zweiter Lauf schweigt ═════════════════════════


def test_ac4_eine_warnung_und_zweiter_lauf_meldet_nichts_erneut():
    uid, senke = _uid("ac4"), []
    trip = _trip("t16-ac4")
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    dienst = _dienst(uid, anbieter, senke)
    jetzt = _ortszeit(trip, "S2", 21)
    assert dienst.check_night_thunder(trip, jetzt) is True
    assert len(senke) == 1
    text = _text(senke)
    assert "nachts ab" in text and "02:00" in text, text
    # eine Vorhersage fuer die Nacht, kein Vergleich mit einem Briefing
    assert "seit dem Briefing" not in text and "verglichen mit" not in text, text
    assert dienst.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is False
    assert len(senke) == 1


def _vorgemeldet(uid: str, trip: Trip, jetzt: datetime, urgency: str) -> None:
    """Dieselbe Nacht wurde schon mit ``urgency`` gemeldet (Gewitter 02:00). Seit
    #3961 warnt die Nacht erst ab „hoch"; eine mittlere Vormeldung kann nur noch
    aus der Zeit davor stammen. Geschrieben ueber die echten Register."""
    from services.alert_gate import HAZARD_CLASS_WET, record_event_identity
    from services.trip_alert_night import NACHT_SCOPE

    beginn = _ortszeit(trip, "S2", 2, tage=1)
    record_event_identity(
        user_id=uid, entity_id=trip.id, hazard_class=HAZARD_CLASS_WET, segment_ids=["Nacht:S2"],
        severity=urgency, now=jetzt, window_start=beginn, window_end=beginn + timedelta(hours=1),
        source="deviation")
    _dienst(uid, _NachtAnbieter(), [])._throttle_store.record(
        NACHT_SCOPE, f"{trip.id}:S2", jetzt, urgency=urgency)


@pytest.mark.parametrize("vorher,erwartet", [("MODERATE", True), ("HIGH", False)])
def test_ac4_verschaerfung_meldet_neu(vorher, erwartet):
    uid, senke = _uid("ac4v"), []
    trip = _trip("t16-ac4v")
    jetzt = _ortszeit(trip, "S2", 21)
    _vorgemeldet(uid, trip, jetzt, vorher)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
    assert dienst.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is erwartet
    assert len(senke) == (1 if erwartet else 0)


# ═══ AC-5: ohne Haekchen kein Abruf, keine Warnung ═══════════════════════════


@pytest.mark.parametrize("level,alarm_ab", [(None, None), ("sensibel", "orange"), ("off", "never")])
def test_ac5_ohne_haekchen_kein_nachtabruf_und_keine_warnung(level, alarm_ab):
    uid, senke = _uid("ac5"), []
    trip = _trip("t16-ac5", wach=(), level=level, alarm_ab=alarm_ab)
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    assert _dienst(uid, anbieter, senke).check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is False
    assert anbieter.abrufe == 0 and senke == []


# ═══ AC-6 / AC-7: Ruhezeit-Ausnahme, eng ═════════════════════════════════════


def test_ac6_warnung_durchbricht_die_ruhezeit_und_protokoll_nennt_sie_nicht():
    uid, senke = _uid("ac6"), []
    trip = _trip("t16-ac6", quiet=("22:00", "07:00"))
    jetzt = _ortszeit(trip, "S2", 2, tage=1)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=4)), senke)
    assert dienst._is_quiet_hours(trip, jetzt) is True, "Messaufbau: 02:00 liegt nicht in der Ruhezeit"
    assert dienst.check_night_thunder(trip, jetzt) is True
    assert len(senke) == 1
    assert "quiet_hours" not in json.dumps(_alert_log(uid))


def test_ac7_die_ruhezeit_stufe_bleibt_fuer_alle_anderen_alarme_bestehen():
    """Die Ausnahme steht allein im Nacht-Pfad: der Aenderungsalarm wertet die
    Ruhezeit weiter aus (Rueckgabe `True` fuer 02:00) -- und der Nacht-Pfad
    ruft sie nie."""
    from services.trip_alert import TripAlertService

    aufrufe = []

    class _Zaehlend(TripAlertService):
        def _is_quiet_hours(self, trip, now):
            aufrufe.append(now)
            return super()._is_quiet_hours(trip, now)

    uid, senke = _uid("ac7"), []
    trip = _trip("t16-ac7", quiet=("22:00", "07:00"))
    jetzt = _ortszeit(trip, "S2", 2, tage=1)
    dienst = _Zaehlend(settings=settings_email_only(), user_id=uid,
                       mail_sink=lambda *a, **k: senke.append((a, k)))
    dienst._night_provider = _NachtAnbieter(_gewitter(trip, stunde=4))
    assert dienst._is_quiet_hours(trip, jetzt) is True      # andere Alarme: weiter still
    aufrufe.clear()
    assert dienst.check_night_thunder(trip, jetzt) is True
    assert aufrufe == [], "Nacht-Pfad darf die Ruhezeit-Stufe nie rufen"


# ═══ AC-8 / #3961: feste Schwelle „hoch" ═════════════════════════════════════


@pytest.mark.parametrize("level", [None, "entspannt", "standard", "sensibel", "off", "gibtsnicht"])
@pytest.mark.parametrize("stufe", [ThunderLevel.NONE, ThunderLevel.LOW, ThunderLevel.MED, ThunderLevel.HIGH])
def test_3961_alte_stufe_aendert_die_schwelle_nicht(level, stufe):
    """#3960 AC-7 (loest #16 AC-8 ab): gewarnt wird bei „hoch" und nur dort."""
    uid, senke = _uid("3961"), []
    trip = _trip("t3961", level=level)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=stufe)), senke)
    erwartet = stufe == ThunderLevel.HIGH
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is erwartet
    assert len(senke) == (1 if erwartet else 0)


@pytest.mark.parametrize("alarm_ab", [None, "orange", "red", "never"])
@pytest.mark.parametrize("gewitter", ["an", "aus", "ungelistet", "nie eingestellt"])
@pytest.mark.parametrize("stufe", [ThunderLevel.MED, ThunderLevel.HIGH])
def test_3961_schwelle_unabhaengig_von_alarm_ab_und_auswahl(alarm_ab, gewitter, stufe):
    """#3960 AC-7: das Haekchen ist die einzige Einstellung, auch bei „Nie", bei
    abgewaehltem Gewitter und mit alter Stufe „sensibel" (loest #3946 AC-5 ab)."""
    uid, senke = _uid("3961a"), []
    trip = _trip("t3961a", level="sensibel", alarm_ab=alarm_ab)
    trip.display_config.metrics = {
        "an": [MetricConfig(metric_id="thunder", enabled=True)],
        "aus": [MetricConfig(metric_id="thunder", enabled=False)],
        "ungelistet": [MetricConfig(metric_id="gust", enabled=True)],
        "nie eingestellt": [],
    }[gewitter]
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=stufe)), senke)
    erwartet = stufe == ThunderLevel.HIGH
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is erwartet
    assert len(senke) == (1 if erwartet else 0)


# ═══ AC-9: Fensterkanten, Zone vom Etappenziel ═══════════════════════════════


@pytest.mark.parametrize("ort", [WIEN, ISLAND], ids=["wien", "island"])
@pytest.mark.parametrize("stunde,tage,erwartet", [
    (5, 1, True),      # 05:00 Ortszeit: drin
    (6, 1, False),     # 06:00: Fensterende (halboffen)
    (15, 1, False),    # 15:00 am Folgetag: draussen
])
def test_ac9_fensterkanten_in_ortszeit(ort, stunde, tage, erwartet):
    uid, senke = _uid("ac9"), []
    trip = _trip("t16-ac9", ort=ort)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=stunde, tage=tage)), senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is erwartet


def test_ac9_nach_dem_fensterende_wird_nichts_mehr_geprueft():
    uid, senke = _uid("ac9b"), []
    trip = _trip("t16-ac9b")
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=5))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 6, tage=1, minute=1)) is False
    assert anbieter.abrufe == 0


def test_ac9_vor_der_ankunft_wird_nicht_gewarnt():
    uid, senke = _uid("ac9c"), []
    trip = _trip("t16-ac9c")
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, _ankunft_utc(trip) - timedelta(minutes=5)) is False
    assert senke == []


# ═══ AC-10: Mandantentrennung ════════════════════════════════════════════════


def test_ac10_nur_der_erste_nutzer_wird_gewarnt_zustand_je_nutzer():
    a, b, senke_a, senke_b = _uid("ac10a"), _uid("ac10b"), [], []
    versatz = _eindeutiger_versatz()
    trip_a = _trip("t16-ac10", versatz=versatz)
    trip_b = _trip("t16-ac10", versatz=versatz, wach=())
    stufen = _gewitter(trip_a, stunde=2)
    jetzt = _ortszeit(trip_a, "S2", 21)
    assert _dienst(a, _NachtAnbieter(stufen), senke_a).check_night_thunder(trip_a, jetzt) is True
    assert _dienst(b, _NachtAnbieter(stufen), senke_b).check_night_thunder(trip_b, jetzt) is False
    assert len(senke_a) == 1 and senke_b == []
    assert (get_data_dir(a) / "alert_log.json").exists()
    assert not (get_data_dir(b) / "alert_log.json").exists()
    assert not (get_data_dir(b) / "throttle_state.json").exists()
    assert (get_data_dir(a) / "throttle_state.json").exists()


# ═══ AC-11: vier Kanaele, ein Inhalt ═════════════════════════════════════════


def test_ac11_vier_kanaele_tragen_dieselbe_aussage(monkeypatch):
    rig = KanalRig(monkeypatch)
    try:
        uid = _uid("ac11")
        jetzt_echt = datetime.now(timezone.utc)
        premium_profil_schreiben(uid, reply_at=jetzt_echt - timedelta(minutes=5))
        trip = _trip("t16-ac11")
        trip.alert_channels = kanal_auswahl("email", "telegram", "sms", "premium_sms")
        trip.alert_channel_thresholds = {"sms": "LOW", "premium_sms": "LOW"}
        senke: list = []
        from services.trip_alert import TripAlertService

        dienst = TripAlertService(
            settings=rig.settings(premium_reply_at=jetzt_echt - timedelta(minutes=5)),
            user_id=uid, throttle_hours=0,
        )
        dienst._night_provider = _NachtAnbieter(_gewitter(trip, stunde=2))
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
        for kanal in ("email", "telegram", "sms", "premium_sms"):
            assert rig.anzahl_angenommen(kanal) == 1, f"{kanal}: {rig}"
        roh = rig.angenommen["email"][-1]["roh"]
        mail = email_mod.message_from_string(roh)
        klartext = next(t.get_payload(decode=True).decode() for t in mail.walk()
                        if t.get_content_type() == "text/plain")
        assert "nachts ab" in klartext and "02:00" in klartext
        telegram = json.dumps(rig.angenommen["telegram"][-1], ensure_ascii=False)
        assert "nachts ab" in telegram and "02:00" in telegram
        for kanal in ("sms", "premium_sms"):
            text = rig.angenommen[kanal][-1]["text"]
            assert len(text) <= 160, text
            assert "02" in text, text   # Beginn-Stunde als Protokoll-Token (@..02)
        del senke
    finally:
        rig.stoppen()


# ═══ AC-12: englisch ═════════════════════════════════════════════════════════


def test_ac12_englisch_ueber_den_katalog():
    uid, senke = _uid("ac12"), []
    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["language"] = "en"
    pfad.write_text(json.dumps(profil))
    trip = _trip("t16-ac12")
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
    text = _text(senke)
    assert "at night from" in text and "nachts" not in text, text


def test_ac12_katalogschluessel_in_beiden_sprachen():
    from i18n import t

    assert t("alarm.abweichung.nachts_ab", "de", zeit="02:00") == "nachts ab 02:00"
    assert t("alarm.abweichung.nachts_ab", "en", zeit="02:00") == "at night from 02:00"


# ═══ AC-13: Fehler und Pause ═════════════════════════════════════════════════


def test_ac13_anbieterausfall_wird_benannt_geloggt_und_wirft_nicht(caplog):
    uid, senke = _uid("ac13"), []
    trip = _trip("t16-ac13")
    dienst = _dienst(uid, _NachtAnbieter(fehler=True), senke)
    with caplog.at_level(logging.WARNING):
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is False
    assert senke == []
    assert any("Nacht-Gewitter" in r.getMessage() and "t16-ac13" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]


def test_ac13_pausierter_trip_ohne_abruf_und_ohne_warnung():
    uid, senke = _uid("ac13p"), []
    trip = _trip("t16-ac13p")
    trip.paused_at = "2026-08-01T00:00:00+00:00"
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    assert _dienst(uid, anbieter, senke).check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is False
    assert anbieter.abrufe == 0 and senke == []


# Orte ohne Sommerzeit, die zusammen jede UTC-Stunde mit Ortsnacht abdecken
# (Ortsnacht [20:00, 04:00) = UTC 20-04 / 03-11 / 11-19 / 12-20). Grosse
# Landflaechen: auch die versetzten Testpunkte (+0.42 Grad) bleiben in derselben
# Zone (Pitcairn faellt dafuer aus: versetzt liegt es in Etc/GMT+9).
NACHTORTE = (
    (64.13, -21.90),    # Reykjavik, Atlantic/Reykjavik (UTC+0)
    (33.45, -112.07),   # Phoenix, America/Phoenix (UTC-7)
    (35.68, 139.69),    # Tokio, Asia/Tokyo (UTC+9)
    (-31.95, 115.86),   # Perth, Australia/Perth (UTC+8)
)
_FEHLERORT, _GUTERORT = 0.31, 0.37


def _nachtort(jetzt: datetime) -> tuple[float, float] | None:
    """Erster Ort aus NACHTORTE, an dem `jetzt` in [20:00, 04:00) Ortszeit liegt
    (Zone aus den Koordinaten, keine hart codierten Versaetze)."""
    for ort in NACHTORTE:
        stunde = jetzt.astimezone(tz_for_coords(*ort)).hour
        if stunde >= 20 or stunde < 4:
            return ort
    return None


def _nacht_trip(tid: str, basis: tuple[float, float], off: float, jetzt: datetime) -> Trip:
    """Etappe am Ortsdatum von (jetzt - 8 h), Start 08:00 Ortszeit, Nacht-Haekchen."""
    etappentag = (jetzt.astimezone(tz_for_coords(*basis)) - timedelta(hours=8)).date()
    lat, lon = basis[0] + off, basis[1]
    stage = Stage(
        id="S1", name="Heute", date=etappentag, start_time=time(8, 0),
        waypoints=[Waypoint(id="A", name="Start", lat=lat, lon=lon, elevation_m=500.0),
                   Waypoint(id="B", name="Ziel", lat=lat + 0.05, lon=lon + 0.05, elevation_m=700.0)],
        night_watch=True,
    )
    t = Trip(id=tid, name=tid, stages=[stage], official_warnings=None, corridors=[])
    t.alert_channels = kanal_auswahl("email")
    t.alert_cooldown_minutes = 0
    t.official_alert_triggers_enabled = False
    return t


def _gewitterstunde(jetzt: datetime) -> datetime:
    return (jetzt + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)


def _im_nachtfenster(trip: Trip, *zeiten: datetime) -> bool:
    from services.trip_alert_night import nachtfenster

    fenster = nachtfenster(trip, trip.stages[0])
    return fenster is not None and all(fenster[1] <= z < fenster[2] for z in zeiten)


@pytest.mark.parametrize("stunde", range(24))
def test_ac13_nachtort_fuer_jede_utc_stunde_gefunden(stunde):
    """Der Verdrahtungstest ist zeitunabhaengig: zu jeder UTC-Zeit liegt einer
    der Orte in seiner Nacht, und jetzt wie Gewitterstunde liegen im echten
    Nachtfenster beider Test-Trips."""
    for minute in (0, 30, 59):
        jetzt = datetime(2026, 12, 3, stunde, minute, tzinfo=timezone.utc)
        basis = _nachtort(jetzt)
        assert basis is not None, f"kein Nachtort um {jetzt:%H:%M} UTC"
        for off in (_FEHLERORT, _GUTERORT):
            trip = _nacht_trip("t16-probe", basis, off, jetzt)
            assert _im_nachtfenster(trip, jetzt, _gewitterstunde(jetzt)), (
                f"{jetzt:%H:%M} UTC nicht im Nachtfenster bei {basis}+{off}"
            )


def test_ac13_lauf_prueft_weitere_trips_trotz_ausfall_eines_trips(tmp_path):
    """check_all_trips (echte Uhr): Trip A mit Anbieter-Ausfall, Trip B mit
    Gewitter -- B wird trotzdem gewarnt, der Lauf bricht nicht ab.

    Zeitunabhaengig: Basisort ist der, an dem es gerade Nacht ist."""
    from app.loader import save_trip
    from services.trip_alert import TripAlertService

    uid, senke = _uid("ac13l"), []
    jetzt = datetime.now(timezone.utc)
    basis = _nachtort(jetzt)
    assert basis is not None, f"kein Nachtort fuer {jetzt.isoformat()}"
    stufen = {_gewitterstunde(jetzt): ThunderLevel.HIGH}

    class _Ortsabhaengig(_NachtAnbieter):
        def fetch_forecast(self, location, *a, **k):
            self.fehler = abs(location.latitude - (basis[0] + _FEHLERORT + 0.05)) < 0.01
            return super().fetch_forecast(location, *a, **k)

    trip_a = _nacht_trip("t16-a-fehler", basis, _FEHLERORT, jetzt)
    trip_b = _nacht_trip("t16-b-gut", basis, _GUTERORT, jetzt)
    assert _im_nachtfenster(trip_b, jetzt, _gewitterstunde(jetzt)), (
        f"Vorbedingung: {jetzt.isoformat()} nicht im Nachtfenster am Basisort {basis}"
    )
    save_trip(trip_a, user_id=uid)
    save_trip(trip_b, user_id=uid)
    dienst = TripAlertService(settings=settings_email_only(), user_id=uid, throttle_hours=0,
                              mail_sink=lambda *a, **kw: senke.append((a, kw)))
    dienst._night_provider = _Ortsabhaengig(stufen)
    ergebnis = dienst.check_all_trips()
    assert ergebnis.checked == 2
    assert ergebnis.alerts_sent == 1 and len(senke) == 1


# ═══ AC-14: Pausentag / Etappe ohne Wegpunkte ════════════════════════════════


def test_ac14_pausentag_mit_haekchen_ohne_warnung_und_ohne_fehler():
    uid, senke = _uid("ac14"), []
    v = _eindeutiger_versatz()
    pause = Stage(id="S2", name="Ruhetag", date=TAG + timedelta(days=1), waypoints=[], night_watch=True)
    basis = _trip("t16-ac14", versatz=v, wach=())
    trip = _trip("t16-ac14", versatz=v, stages=[basis.stages[0], pause, basis.stages[2]])
    anbieter = _NachtAnbieter({})
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, datetime.combine(TAG + timedelta(days=1), time(21, 0), tzinfo=timezone.utc)) is False
    assert anbieter.abrufe == 0 and senke == []


# ═══ Mutations-Luecken des Adversary (F001-F005) ═════════════════════════════


def _ohne_briefing(trip: Trip) -> Trip:
    """Briefing ausgeschaltet: die Vorlauf-Sperre kann nicht die Ursache sein."""
    from app.models import TripReportConfig

    trip.report_config = TripReportConfig(trip_id=trip.id, enabled=False, send_email=True)
    return trip


def test_f001_briefing_in_minuten_ersetzt_die_nachtwarnung():
    """Ein geplantes, noch nicht versuchtes Briefing in Minuten bringt die Lage
    ohnehin: keine Nacht-Warnung, kein Abruf. Kontrolle: ohne Briefing geht sie raus."""
    from app.models import TripReportConfig

    uid, senke = _uid("f001"), []
    versatz = _eindeutiger_versatz()
    trip = _trip("t16-f001", versatz=versatz)
    jetzt = _ortszeit(trip, "S2", 21)
    # Abend-Briefing 21:30 Ortszeit (zielt auf die Folgeetappe S3), Vorlauf 60 min.
    trip.report_config = TripReportConfig(
        trip_id=trip.id, enabled=True, send_email=True,
        morning_time=time(7, 0), evening_time=time(21, 30),
    )
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    assert _dienst(uid, anbieter, senke).check_night_thunder(trip, jetzt) is False
    assert anbieter.abrufe == 0 and senke == []
    # Kontrolle: dasselbe ohne Briefing -> Warnung
    kontrolle = _ohne_briefing(_trip("t16-f001", versatz=versatz))
    assert _dienst(_uid("f001k"), _NachtAnbieter(_gewitter(kontrolle, stunde=2)), []) \
        .check_night_thunder(kontrolle, jetzt) is True


@pytest.mark.parametrize("vorher", [timedelta(minutes=5), timedelta(hours=3)])
def test_f002_vor_der_ankunft_nie_gewarnt_auch_ohne_briefing(vorher):
    uid, senke = _uid("f002"), []
    trip = _ohne_briefing(_trip("t16-f002"))
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, _ankunft_utc(trip) - vorher) is False
    assert anbieter.abrufe == 0 and senke == []
    # Kontrolle: kurz nach der Ankunft geht dieselbe Lage raus
    assert dienst.check_night_thunder(trip, _ankunft_utc(trip) + timedelta(minutes=10)) is True


def test_f003_vergangene_nachtstunde_loest_keine_warnung_aus():
    """Gewitter um 01:00, geprueft um 03:00: die Stunde liegt hinter uns."""
    uid, senke = _uid("f003"), []
    trip = _trip("t16-f003")
    jetzt = _ortszeit(trip, "S2", 3, tage=1)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=1)), senke)
    assert dienst.check_night_thunder(trip, jetzt) is False
    assert senke == []
    # Kontrolle: Gewitter um 04:00 (noch kommend) warnt (frischer Modelllauf)
    from services.weather_cache import get_shared_weather_cache

    get_shared_weather_cache().clear()
    spaeter = _dienst(_uid("f003k"), _NachtAnbieter(_gewitter(trip, stunde=4)), senke)
    assert spaeter.check_night_thunder(trip, jetzt) is True


def test_f004_tageszaehler_steht_nach_dem_versand_auf_eins():
    from services import alert_daily_limit

    uid, senke = _uid("f004"), []
    trip = _trip("t16-f004")
    jetzt = _ortszeit(trip, "S2", 21)
    assert alert_daily_limit.load(uid, jetzt, _zone(trip)) == 0
    assert _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke) \
        .check_night_thunder(trip, jetzt) is True
    assert alert_daily_limit.load(uid, jetzt, _zone(trip)) == 1


def test_f005_etappennummer_der_nacht_steht_in_der_sms(monkeypatch):
    """Die Nachricht nennt die Etappe, deren Nacht gemeint ist (S2), nicht die
    des heutigen Ortstags (die Uhr steht hier auf 2026-08-13)."""
    rig = KanalRig(monkeypatch)
    try:
        uid = _uid("f005")
        echt = datetime.now(timezone.utc)
        premium_profil_schreiben(uid, reply_at=echt - timedelta(minutes=5))
        trip = _trip("t16-f005")
        trip.alert_channels = kanal_auswahl("sms")
        trip.alert_channel_thresholds = {"sms": "LOW"}
        from services.trip_alert import TripAlertService

        dienst = TripAlertService(
            settings=rig.settings(premium_reply_at=echt - timedelta(minutes=5)),
            user_id=uid, throttle_hours=0,
        )
        dienst._night_provider = _NachtAnbieter(_gewitter(trip, stunde=2))
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
        text = rig.angenommen["sms"][-1]["text"]
        assert text.lstrip().startswith("S2 "), text
    finally:
        rig.stoppen()


# ═══ Mutations-Luecken des Adversary, Runde 2 (F001-F007) ════════════════════


def _frische_vorhersage() -> None:
    """Neuer Modelllauf: der prozessweite Rohdaten-Cache wird geleert."""
    from services.weather_cache import get_shared_weather_cache

    get_shared_weather_cache().clear()


def _mit_sperrzeit(trip: Trip, minuten: int = 120) -> Trip:
    trip.alert_cooldown_minutes = minuten
    return trip


def _nacht_eintraege(uid: str) -> dict:
    pfad = get_data_dir(uid) / "throttle_state.json"
    if not pfad.exists():
        return {}
    return {k: v for k, v in json.loads(pfad.read_text()).items() if "nacht" in k}


def test_r2_f001_sperrzeit_haelt_ein_neues_gewitterfenster_gleicher_stufe_zurueck():
    """Zweites Gewitter (05:00, gleiche Stufe) liegt NICHT im Fenster des ersten
    (02:00): die Ereignis-Identitaet laesst es durch, nur die Sperrzeit haelt es.
    Kontrolle ohne Sperrzeit: dieselbe Abfolge warnt zweimal."""
    for sperrzeit, erwartet in ((120, 1), (0, 2)):
        _frische_vorhersage()
        uid, senke = _uid("r2f001"), []
        trip = _mit_sperrzeit(_trip("t16-r2f001"), sperrzeit)
        jetzt = _ortszeit(trip, "S2", 21)
        assert _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke) \
            .check_night_thunder(trip, jetzt) is True
        _frische_vorhersage()
        zweiter = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=5)), senke)
        assert zweiter.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is (erwartet == 2)
        assert len(senke) == erwartet, f"Sperrzeit {sperrzeit}: {len(senke)} Warnungen"


@pytest.mark.parametrize("vorher,erwartet", [("MODERATE", True), ("HIGH", False)])
def test_r2_f001_verschaerfung_bricht_die_sperrzeit(vorher, erwartet):
    """Neues Gewitterfenster (05:00): nur die Sperrzeit entscheidet."""
    uid, senke = _uid("r2f001v"), []
    trip = _mit_sperrzeit(_trip("t16-r2f001v"))
    jetzt = _ortszeit(trip, "S2", 21)
    _vorgemeldet(uid, trip, jetzt, vorher)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=5)), senke)
    assert dienst.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is erwartet
    assert len(senke) == (1 if erwartet else 0)


def test_r2_f001_sperrzeit_gilt_je_etappe():
    """S2 warnt in ihrer Nacht; S3 (ebenfalls mit Haekchen) wird in IHRER Nacht
    trotz laufender Sperrzeit derselben Reise gewarnt."""
    uid, senke = _uid("r2f001e"), []
    trip = _mit_sperrzeit(_trip("t16-r2f001e", wach=("S2", "S3")))
    stufen = {**_gewitter(trip, stunde=2), **_gewitter(trip, stunde=2, stage_id="S3")}
    dienst = _dienst(uid, _NachtAnbieter(stufen), senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S3", 21)) is True
    assert len(senke) == 2


def _tarif(uid: str, tier: str) -> None:
    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["tier"] = tier
    pfad.write_text(json.dumps(profil))


@pytest.mark.parametrize("heute_zugestellt,erwartet", [("HIGH", False), ("MODERATE", True)])
def test_r2_f002_tages_obergrenze_sperrt_ausser_bei_eskalation(heute_zugestellt, erwartet):
    """Free-Tarif: das Budget fuer Vorhersage-Alarme ist nach EINER Meldung
    erschoepft. Heute schon HIGH zugestellt -> Nacht-HIGH bleibt aus; heute nur
    MODERATE -> Nacht-HIGH ist eine Eskalation und bricht durch."""
    from services import alert_daily_limit

    uid, senke = _uid("r2f002"), []
    _tarif(uid, "free")
    trip = _trip("t16-r2f002")
    jetzt = _ortszeit(trip, "S2", 21)
    alert_daily_limit.increment(uid, jetzt, _zone(trip), urgency=heute_zugestellt)
    assert alert_daily_limit.is_allowed(uid, jetzt, _zone(trip), reason="forecast_change") is False, \
        "Messaufbau: Tageszaehler nicht erschoepft"
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
    assert dienst.check_night_thunder(trip, jetzt) is erwartet
    assert len(senke) == (1 if erwartet else 0)
    if not erwartet:
        assert "daily_limit" in json.dumps(_alert_log(uid)), _alert_log(uid)


def test_r2_f003_lauf_warnt_auch_in_der_ruhezeit(tmp_path):
    """check_all_trips (echte Uhr) mit Ruhezeit 19:00-05:00, die die Ortszeit
    des Nachtorts sicher einschliesst: die Nacht-Warnung kommt trotzdem an."""
    from app.loader import save_trip
    from services.trip_alert import TripAlertService

    uid, senke = _uid("r2f003"), []
    jetzt = datetime.now(timezone.utc)
    basis = _nachtort(jetzt)
    assert basis is not None, f"kein Nachtort fuer {jetzt.isoformat()}"
    trip = _nacht_trip("t16-r2f003", basis, _GUTERORT, jetzt)
    trip.alert_quiet_from, trip.alert_quiet_to = "19:00", "05:00"
    assert _im_nachtfenster(trip, jetzt, _gewitterstunde(jetzt))
    save_trip(trip, user_id=uid)
    dienst = TripAlertService(settings=settings_email_only(), user_id=uid, throttle_hours=0,
                              mail_sink=lambda *a, **kw: senke.append((a, kw)))
    assert dienst._is_quiet_hours(trip, jetzt) is True, "Messaufbau: jetzt nicht in der Ruhezeit"
    dienst._night_provider = _NachtAnbieter({_gewitterstunde(jetzt): ThunderLevel.HIGH})
    ergebnis = dienst.check_all_trips()
    assert ergebnis.alerts_sent == 1 and len(senke) == 1


def test_r2_f004_nach_dem_fensterende_kein_abruf_auch_ohne_briefing():
    uid, senke = _uid("r2f004"), []
    trip = _ohne_briefing(_trip("t16-r2f004"))
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=5))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 6, tage=1, minute=30)) is False
    assert anbieter.abrufe == 0 and senke == []
    # Kontrolle: um 04:30 (im Fenster) wird abgerufen und gewarnt
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 4, tage=1, minute=30)) is True
    assert anbieter.abrufe == 1


def test_r2_f005_nicht_zugestellt_bucht_nichts_und_der_folgelauf_warnt(monkeypatch, caplog):
    from services import alert_daily_limit
    from services.trip_alert import TripAlertService

    rig = KanalRig(monkeypatch)
    try:
        uid = _uid("r2f005")
        trip = _mit_sperrzeit(_trip("t16-r2f005"))
        jetzt = _ortszeit(trip, "S2", 21)
        dienst = TripAlertService(settings=rig.settings(), user_id=uid, throttle_hours=2)
        dienst._night_provider = _NachtAnbieter(_gewitter(trip, stunde=2))
        rig.modus["email"] = "fehler"
        with caplog.at_level(logging.WARNING, logger="trip_alert"):
            assert dienst.check_night_thunder(trip, jetzt) is False
        # F-R4-3: die Nicht-Zustellung ist im Betriebslog benannt sichtbar
        assert any(r.levelno == logging.WARNING and r.name == "trip_alert"
                   and "nicht zugestellt" in r.getMessage()
                   and "t16-r2f005" in r.getMessage() and "S2" in r.getMessage()
                   for r in caplog.records), [r.getMessage() for r in caplog.records]
        assert rig.anzahl_versuche("email") >= 1 and rig.anzahl_angenommen("email") == 0
        assert _nacht_eintraege(uid) == {}
        assert alert_daily_limit.load(uid, jetzt, _zone(trip)) == 0
        rig.modus["email"] = "ok"
        assert dienst.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is True
        assert rig.anzahl_angenommen("email") == 1
        assert alert_daily_limit.load(uid, jetzt, _zone(trip)) == 1
    finally:
        rig.stoppen()


def test_r2_f006_werfende_etappe_stoppt_die_naechste_nicht(caplog):
    """S1 hat einen kaputten Zielpunkt (Breite fehlt) und wirft beim Rechnen
    ihres Nachtfensters; S2 wird trotzdem gewarnt, der Fehler benannt geloggt."""
    uid, senke = _uid("r2f006"), []
    trip = _trip("t16-r2f006", wach=("S1", "S2"))
    s1 = trip.stages[0]
    kaputt = Stage(
        id="S1", name=s1.name, date=s1.date, start_time=s1.start_time, night_watch=True,
        waypoints=[s1.waypoints[0], Waypoint(id="B1", name="Ziel", lat=None,
                                             lon=s1.waypoints[1].lon, elevation_m=1400.0)],
    )
    trip.stages = [kaputt, *trip.stages[1:]]
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
    with caplog.at_level(logging.ERROR):
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
    assert len(senke) == 1
    assert any("Nacht-Gewitter-Pruefung" in r.getMessage() and "t16-r2f006" in r.getMessage()
               and "S1" in r.getMessage() and "fehlgeschlagen" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]


def test_r2_f007_nachtabruf_bucht_im_topf_des_echten_nutzers():
    uid, senke = _uid("r2f007"), []
    trip = _trip("t16-r2f007")
    topf = get_data_dir(uid) / "diagnostics" / "forecast_budget.json"
    assert not topf.exists()
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    assert _dienst(uid, anbieter, senke).check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
    assert anbieter.abrufe == 1
    assert topf.exists(), "Nachtabruf nicht im Budget-Topf des Nutzers gebucht"
    assert "openmeteo" in topf.read_text()


# ═══ Mutations-Luecken des Adversary, Runde 3 (F-R3-1 bis F-R3-3) ════════════


def _heutiger_tageseintrag(uid: str, jetzt: datetime, zone: ZoneInfo) -> dict:
    """Heutiger Zonen-Eintrag des Tageszaehlers, gelesen ueber alert_daily_limit."""
    from services import alert_daily_limit as adl

    return adl._entry_for(
        adl._load_zones(adl._counter_path(uid)), zone, adl._local_date_str(jetzt, zone),
    )


def test_r3_f1_durchbruch_wird_gezaehlt_und_der_deckel_haelt_die_naechste_warnung():
    """Free-Tarif, Budget heute mit einer LOW-Meldung erschoepft. Die Nacht-Warnung
    (HIGH) eskaliert und bricht durch: der Tageszaehler bucht genau einen
    Durchbruch. Hat schon ein anderer Alarm (MODERATE) den Durchbruch belegt,
    haelt der Deckel die Nacht-Warnung zurueck, obwohl HIGH hoeher ist."""
    from services import alert_daily_limit

    for deckel_belegt in (False, True):
        _frische_vorhersage()
        uid, senke = _uid("r3f1"), []
        _tarif(uid, "free")
        trip = _trip("t16-r3f1")
        zone = _zone(trip)
        jetzt = _ortszeit(trip, "S2", 21)
        alert_daily_limit.increment(uid, jetzt, zone, urgency="LOW")
        if deckel_belegt:
            alert_daily_limit.increment(uid, jetzt, zone, urgency="MODERATE", is_escalation_breakthrough=True)
        assert alert_daily_limit.is_allowed(uid, jetzt, zone, reason="forecast_change") is False, \
            "Messaufbau: Tageszaehler nicht erschoepft"

        dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
        assert dienst.check_night_thunder(trip, jetzt) is not deckel_belegt
        assert len(senke) == (0 if deckel_belegt else 1)
        eintrag = _heutiger_tageseintrag(uid, jetzt, zone)
        assert eintrag.get("escalation_breakthroughs") == 1, eintrag
        assert eintrag.get("max_urgency_sent") == ("MODERATE" if deckel_belegt else "HIGH"), eintrag
        assert ("daily_limit" in json.dumps(_alert_log(uid))) is deckel_belegt, _alert_log(uid)
        # Der Deckel gilt danach fuer jede weitere Verschaerfung.
        assert alert_daily_limit.escalation_breaks_through(uid, jetzt, zone, "HIGH") is False


def test_r3_f2_abruf_ohne_ergebnis_wird_als_warnung_geloggt_nicht_als_fehler(caplog):
    """Der Anbieter liefert nichts: kein Versand, eine benannte Warnung
    'ohne Ergebnis' und KEIN Fehler-Log der Fail-soft-Schicht (der Abbruch ist
    geplant, keine Ausnahme beim Auswerten einer leeren Reihe)."""
    uid, senke = _uid("r3f2"), []
    trip = _trip("t16-r3f2")
    anbieter = _NachtAnbieter(fehler=True)
    dienst = _dienst(uid, anbieter, senke)
    with caplog.at_level(logging.WARNING):
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is False
    meldungen = [(r.levelno, r.name, r.getMessage()) for r in caplog.records]
    assert anbieter.abrufe >= 1 and senke == []
    assert any(stufe == logging.WARNING and "ohne Ergebnis" in text and "t16-r3f2" in text
               and "S2" in text for stufe, _, text in meldungen), meldungen
    assert not any(stufe >= logging.ERROR and name == "trip_alert" for stufe, name, _ in meldungen), \
        meldungen
    assert not any("fehlgeschlagen" in text for _, _, text in meldungen), meldungen


def test_r3_f3_sperrzeit_wird_mit_der_echten_uhr_gebucht():
    """Der Lauf wertet zu einem uebergebenen Zeitpunkt (hier die Nacht vom
    12./13.08.2026, weit vor der echten Uhr) aus; Sperrzeit und Identitaet
    stempeln aber den echten Versandzeitpunkt."""
    from services.trip_alert_night import NACHT_SCOPE

    uid, senke = _uid("r3f3"), []
    trip = _trip("t16-r3f3")
    jetzt = _ortszeit(trip, "S2", 21)
    vorher = datetime.now(timezone.utc)
    assert vorher - jetzt > timedelta(days=1), "Messaufbau: Pruefzeitpunkt nicht in der Vergangenheit"
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
    assert dienst.check_night_thunder(trip, jetzt) is True
    nachher = datetime.now(timezone.utc)
    gestempelt, dringlichkeit = dienst._throttle_store.last_sent_with_urgency(
        NACHT_SCOPE, f"{trip.id}:S2",
    )
    assert gestempelt is not None and dringlichkeit == "HIGH", (gestempelt, dringlichkeit)
    assert vorher <= gestempelt <= nachher, (gestempelt, vorher, nachher, jetzt)
    # F-R4-2: auch die Ereignis-Identitaet traegt den echten Versandzeitpunkt,
    # gelesen ueber das Melde-Gedaechtnis des Trips (AlertStateService.load).
    from services.alert_state import AlertStateService

    identitaeten = [
        e for k, e in AlertStateService(user_id=uid).load(trip.id).items()
        if k.startswith("event_identity:") and "Nacht:S2" in (e.get("segment_ids") or [])
    ]
    assert len(identitaeten) == 1, identitaeten
    gemeldet = datetime.fromisoformat(identitaeten[0]["reported_at"])
    assert vorher <= gemeldet <= nachher, (gemeldet, vorher, nachher, jetzt)


# ═══ Mutations-Luecken des Adversary, Runde 4 (F-R4-1) ═══════════════════════


def test_r4_f1_normale_nachtwarnung_verbraucht_den_tages_durchbruch_nicht():
    """Free-Tarif, Budget heute noch frei: die Nacht-Warnung ist ein NORMALER
    Alarm und bucht keinen Durchbruch. Ist das Budget dagegen durch eine normale
    MODERATE-Meldung erschoepft, geht die Nacht-Warnung (HIGH) als echte
    Eskalation durch -- und erst sie belegt den Durchbruch."""
    from services import alert_daily_limit

    for vorher, durchbrueche in ((None, 0), ("MODERATE", 1)):
        _frische_vorhersage()
        uid, senke = _uid("r4f1"), []
        _tarif(uid, "free")
        trip = _trip("t16-r4f1")
        zone = _zone(trip)
        jetzt = _ortszeit(trip, "S2", 21)
        if vorher:
            alert_daily_limit.increment(uid, jetzt, zone, urgency=vorher)
        assert alert_daily_limit.is_allowed(uid, jetzt, zone, reason="forecast_change") is (vorher is None), \
            "Messaufbau: Tagesbudget"

        dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2)), senke)
        assert dienst.check_night_thunder(trip, jetzt) is True
        assert len(senke) == 1
        eintrag = _heutiger_tageseintrag(uid, jetzt, zone)
        assert vorher or eintrag.get("count") == 1, eintrag
        assert (eintrag.get("escalation_breakthroughs") or 0) == durchbrueche, eintrag
        assert eintrag.get("max_urgency_sent") == "HIGH", eintrag
        assert alert_daily_limit.is_allowed(uid, jetzt, zone, reason="forecast_change") is False


# ═══ Mutations-Luecken des Adversary, Runde 5 (F-R5-1 bis F-R5-3) ════════════


def _nacht_identitaeten(uid: str, trip: Trip, stage_id: str = "S2") -> list:
    """Ereignis-Identitaeten der Nacht, gelesen ueber AlertStateService.load."""
    from services.alert_state import AlertStateService

    return [
        e for k, e in AlertStateService(user_id=uid).load(trip.id).items()
        if k.startswith("event_identity:") and f"Nacht:{stage_id}" in (e.get("segment_ids") or [])
    ]


def test_r5_f1_mehrere_gewitterstunden_beginn_der_ersten_ab_der_schwelle():
    """Nacht mit LOW 00:00 und MED 01:00 (beide unter der festen Schwelle, #3961),
    HIGH 02:00, nichts 03:00, HIGH 04:00: Stufe HIGH, Beginn = ERSTE Stunde ab
    Schwelle (02:00), Fensterende der Identitaet = letzte Treffer-Stunde + 1 h.
    Die alte Stufe „sensibel" zieht den Beginn nicht auf 01:00 vor."""
    uid, senke = _uid("r5f1"), []
    trip = _trip("t16-r5f1", level="sensibel")
    stufen = {
        **_gewitter(trip, stunde=0, stufe=ThunderLevel.LOW),
        **_gewitter(trip, stunde=1, stufe=ThunderLevel.MED),
        **_gewitter(trip, stunde=2, stufe=ThunderLevel.HIGH),
        **_gewitter(trip, stunde=4, stufe=ThunderLevel.HIGH),
    }
    beginn = _ortszeit(trip, "S2", 2, tage=1)
    ende = _ortszeit(trip, "S2", 5, tage=1)
    dienst = _dienst(uid, _NachtAnbieter(stufen), senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
    assert len(senke) == 1
    text = _text(senke)
    zeile = next((z for z in text.splitlines() if "nachts ab" in z), "")
    # Zeitangabe der Wo-&-wann-Zeile endet auf die Beginn-Stunde (davor ggf.
    # ein relativer Tagesbezug, weil der Pruefzeitpunkt in der Vergangenheit liegt)
    assert zeile.rstrip().endswith("02:00"), text

    from services.trip_alert_night import NACHT_SCOPE

    _, dringlichkeit = dienst._throttle_store.last_sent_with_urgency(NACHT_SCOPE, f"{trip.id}:S2")
    assert dringlichkeit == "HIGH", dringlichkeit
    eintraege = [e for e in _alert_log(uid) if e.get("entity_id") == trip.id]
    assert len(eintraege) == 1, eintraege
    assert eintraege[0].get("severity") == "HIGH", eintraege[0]
    assert datetime.fromisoformat(eintraege[0]["event_at"]) == beginn, eintraege[0]
    identitaeten = _nacht_identitaeten(uid, trip)
    assert len(identitaeten) == 1, identitaeten
    assert identitaeten[0]["severity"] == "HIGH", identitaeten[0]
    assert datetime.fromisoformat(identitaeten[0]["window_start"]) == beginn, identitaeten[0]
    assert datetime.fromisoformat(identitaeten[0]["window_end"]) == ende, identitaeten[0]


def test_r5_f2_genau_um_06_00_wird_nicht_mehr_abgerufen():
    """Fensterende halboffen: um 06:00:00 Ortszeit (sekundengenau) ist die Nacht
    vorbei, es wird nichts mehr abgerufen. Kontrolle: eine Sekunde davor schon."""
    uid, senke = _uid("r5f2e"), []
    trip = _ohne_briefing(_trip("t16-r5f2e"))
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=5))
    dienst = _dienst(uid, anbieter, senke)
    sechs = _ortszeit(trip, "S2", 6, tage=1)
    assert dienst.check_night_thunder(trip, sechs) is False
    assert anbieter.abrufe == 0 and senke == []
    dienst.check_night_thunder(trip, sechs - timedelta(seconds=1))
    assert anbieter.abrufe == 1


def test_r5_f2_genau_bei_der_ankunft_wird_schon_gewarnt():
    """Fensterbeginn inklusive: zum Ende des Ziel-Segments (sekundengenau) gilt
    die Nacht bereits, das Gewitter um 02:00 wird gemeldet."""
    uid, senke = _uid("r5f2a"), []
    trip = _ohne_briefing(_trip("t16-r5f2a"))
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=2))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, _ankunft_utc(trip)) is True
    assert anbieter.abrufe == 1 and len(senke) == 1


@pytest.mark.parametrize("abstand,erwartet", [
    (timedelta(minutes=120), True),                         # Sperrzeit genau abgelaufen
    (timedelta(minutes=120) - timedelta(seconds=1), False),  # eine Sekunde davor: gesperrt
])
def test_r5_f2_sperrzeit_endet_sekundengenau(abstand, erwartet):
    """Sperrzeit 120 min, zuletzt gleiche Stufe (HIGH) gebucht: genau 120 min
    danach ist sie abgelaufen, eine Sekunde vorher haelt sie noch. Das neue
    Gewitter hat keine Ereignis-Identitaet, nur die Sperrzeit entscheidet."""
    from services.trip_alert_night import NACHT_SCOPE

    uid, senke = _uid("r5f2s"), []
    trip = _mit_sperrzeit(_trip("t16-r5f2s"), 120)
    jetzt = _ortszeit(trip, "S2", 23)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=4)), senke)
    dienst._throttle_store.record(NACHT_SCOPE, f"{trip.id}:S2", jetzt - abstand, urgency="HIGH")
    assert dienst.check_night_thunder(trip, jetzt) is erwartet
    assert len(senke) == (1 if erwartet else 0)


@pytest.mark.parametrize("stufe,erwartet", [(ThunderLevel.MED, False), (ThunderLevel.HIGH, True)])
def test_r5_f3_ohne_gewitter_einstellung_gilt_dieselbe_schwelle(stufe, erwartet):
    """Trip ohne jede Gewitter-Einstellung (keine Anzeige-Konfiguration): auch
    hier gilt die feste Schwelle, MED warnt nicht, HIGH warnt."""
    uid, senke = _uid("r5f3"), []
    trip = _trip("t16-r5f3")
    trip.display_config = None
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=stufe)), senke)
    assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is erwartet
    assert len(senke) == (1 if erwartet else 0)


# ═══ Mutations-Luecken des Adversary, Runde 6 (F-R6-1, F-R6-2) ═══════════════


@pytest.mark.parametrize("minute", [15, 59])
def test_r6_f1_gewitter_in_der_laufenden_stunde_wird_gewarnt(minute):
    """Spec: ausgewertet wird ab jetzt, auf die VOLLE STUNDE abgerundet. Ankunft
    20:00, Pruefung um 22:15 bzw. 22:59 (Nachtfenster, kein Briefing), Gewitter
    nur in der Stunde 22:00: die laufende Stunde zaehlt, die Warnung geht raus."""
    uid, senke = _uid("r6f1"), []
    trip = _ohne_briefing(_trip("t16-r6f1"))
    jetzt = _ortszeit(trip, "S2", 22, minute=minute)
    assert _ankunft_utc(trip) < jetzt, "Messaufbau: Pruefzeit liegt vor der Ankunft"
    anbieter = _NachtAnbieter(_gewitter(trip, stunde=22, tage=0))
    dienst = _dienst(uid, anbieter, senke)
    assert dienst.check_night_thunder(trip, jetzt) is True
    assert anbieter.abrufe == 1 and len(senke) == 1


def test_r6_f2_protokolleintrag_traegt_trip_ziel_und_die_zugestellten_kanaele(monkeypatch):
    """Alarm-Protokoll: der Eintrag gehoert zum Trip (entity_type "trip"), nennt
    als Messpunkt das Etappenziel und als gesendete Kanaele genau die, die
    zugestellt wurden. E-Mail und Telegram gewaehlt, Telegram scheitert: im
    Protokoll steht nur E-Mail als gesendet."""
    from services.trip_alert import TripAlertService

    rig = KanalRig(monkeypatch)
    try:
        uid = _uid("r6f2")
        premium_profil_schreiben(uid, reply_at=datetime.now(timezone.utc) - timedelta(minutes=5))
        trip = _trip("t16-r6f2")
        trip.alert_channels = kanal_auswahl("email", "telegram")
        rig.modus["telegram"] = "fehler"
        dienst = TripAlertService(settings=rig.settings(), user_id=uid, throttle_hours=0)
        dienst._night_provider = _NachtAnbieter(_gewitter(trip, stunde=2))
        assert dienst.check_night_thunder(trip, _ortszeit(trip, "S2", 21)) is True
        assert rig.anzahl_angenommen("email") == 1, rig
        assert rig.anzahl_versuche("telegram") >= 1 and rig.anzahl_angenommen("telegram") == 0, rig
        eintraege = [e for e in _alert_log(uid) if e.get("entity_id") == trip.id]
        assert len(eintraege) == 1, eintraege
        eintrag = eintraege[0]
        assert eintrag.get("entity_type") == "trip", eintrag
        assert eintrag.get("measurement_point") == {"segment_id": "Ziel"}, eintrag
        assert eintrag.get("channels_sent") == ["email"], eintrag
        nicht = {n["channel"]: n["reason"] for n in eintrag.get("channels_not_sent") or []}
        assert nicht.get("telegram") == "delivery_failed", eintrag
    finally:
        rig.stoppen()
