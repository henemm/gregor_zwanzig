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
ORD = {ThunderLevel.NONE: 0, ThunderLevel.LOW: 1, ThunderLevel.MED: 2, ThunderLevel.HIGH: 3}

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


def _trip(trip_id, *, ort=WIEN, wach=("S2",), level=None, quiet=None, versatz=None,
          stages=None) -> Trip:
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


def test_ac4_verschaerfung_meldet_neu():
    uid, senke = _uid("ac4v"), []
    trip = _trip("t16-ac4v", level="sensibel")
    jetzt = _ortszeit(trip, "S2", 21)
    d1 = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=ThunderLevel.MED)), senke)
    assert d1.check_night_thunder(trip, jetzt) is True
    from services.weather_cache import get_shared_weather_cache

    get_shared_weather_cache().clear()   # neuer Modelllauf: frische Vorhersage
    d2 = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=ThunderLevel.HIGH)), senke)
    assert d2.check_night_thunder(trip, jetzt + timedelta(minutes=15)) is True
    assert len(senke) == 2


# ═══ AC-5: ohne Haekchen kein Abruf, keine Warnung ═══════════════════════════


def test_ac5_ohne_haekchen_kein_nachtabruf_und_keine_warnung():
    uid, senke = _uid("ac5"), []
    trip = _trip("t16-ac5", wach=())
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


# ═══ AC-8: Empfindlichkeit x Stufe ═══════════════════════════════════════════


@pytest.mark.parametrize("level,reach", [("entspannt", 3), ("standard", 3), ("sensibel", 2), (None, 3)])
@pytest.mark.parametrize("stufe", [ThunderLevel.NONE, ThunderLevel.LOW, ThunderLevel.MED, ThunderLevel.HIGH])
def test_ac8_schwelle_folgt_der_vorhandenen_empfindlichkeit(level, reach, stufe):
    uid, senke = _uid("ac8"), []
    trip = _trip("t16-ac8", level=level)
    dienst = _dienst(uid, _NachtAnbieter(_gewitter(trip, stunde=2, stufe=stufe)), senke)
    erwartet = ORD[stufe] >= reach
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


def test_ac13_lauf_prueft_weitere_trips_trotz_ausfall_eines_trips(tmp_path):
    """check_all_trips (echte Uhr): Trip A mit Anbieter-Ausfall, Trip B mit
    Gewitter -- B wird trotzdem gewarnt, der Lauf bricht nicht ab."""
    from app.loader import save_trip
    from services.trip_alert import TripAlertService

    uid, senke = _uid("ac13l"), []
    jetzt = datetime.now(timezone.utc)
    zone = tz_for_coords(*ISLAND)
    start = (jetzt - timedelta(hours=7)).astimezone(zone)
    stufen = {(jetzt + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0): ThunderLevel.HIGH}

    def trip(tid: str, off: float) -> Trip:
        lat, lon = ISLAND[0] + off, ISLAND[1]
        stage = Stage(
            id="S1", name="Heute", date=start.date(), start_time=start.time().replace(second=0, microsecond=0),
            waypoints=[Waypoint(id="A", name="Start", lat=lat, lon=lon, elevation_m=500.0),
                       Waypoint(id="B", name="Ziel", lat=lat + 0.05, lon=lon + 0.05, elevation_m=700.0)],
            night_watch=True,
        )
        t = Trip(id=tid, name=tid, stages=[stage], official_warnings=None, corridors=[])
        t.alert_channels = kanal_auswahl("email")
        t.alert_cooldown_minutes = 0
        t.official_alert_triggers_enabled = False
        return t

    fehlerort, guterort = 0.31, 0.37

    class _Ortsabhaengig(_NachtAnbieter):
        def fetch_forecast(self, location, *a, **k):
            if abs(location.latitude - (ISLAND[0] + fehlerort + 0.05)) < 0.01:
                self.fehler = True
            else:
                self.fehler = False
            return super().fetch_forecast(location, *a, **k)

    save_trip(trip("t16-a-fehler", fehlerort), user_id=uid)
    save_trip(trip("t16-b-gut", guterort), user_id=uid)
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
