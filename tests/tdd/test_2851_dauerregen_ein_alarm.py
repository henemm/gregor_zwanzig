"""TDD RED — Issue #2851: Dauerregen > 3 h -> genau EIN Radar-Alarm.

SPEC: docs/specs/modules/fix_2851_dauerregen_ein_alarm.md (AC-1 bis AC-8)

Ursache (Spec "Implementation Details"): die Ereignis-Identitaet vergleicht
Punkt gegen Punkt mit 180 Min gegen `entry.point_at`; unterdrueckte Laeufe
schreiben nichts fort, der Anker bleibt beim ersten Alarm stehen. Nach mehr
als 180 Min laufendem Regen geht ein zweiter voller Alarm raus.

Gemessen wird aus Nutzersicht: Anzahl tatsaechlich gesendeter Alarme ueber
eine Folge echter Laeufe (Takt `3-58/5`), im Trip UND im Ortsvergleich.
Kein Mock()/patch(): echter `check_radar_alerts()` ueber die
`AlarmPruefstrecke`, echter `CompareRadarAlertService`, Frames ueber die
DI-Naht `frame_source=` eines echten `RadarNowcastService`. Gestellte Uhr,
Ort Reykjavik (UTC+0), Ganztags-Etappe (Muster
`test_2009_laufender_regen_vorlauf_entdopplung.py`).
"""
from __future__ import annotations

import json
import os
import stat
import uuid
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from freezegun import freeze_time

from app.loader import get_data_dir, save_location
from services import alert_gate
from services.alert_gate import check_event_identity_gate, record_event_identity
from services.alert_state import AlertStateService
from services.radar_service import RadarNowcastService

from tests.helpers.alarm_pruefstrecke import AlarmPruefstrecke
from tests.helpers.nowcast_gate_fixtures import (
    clean_uid, compare_radar_service, location, radar_preset, reset_radar_cache,
    save_trip, settings_email_only, write_presets, write_user_tier,
)
from tests.helpers.radar_vorlauf_strecke import ETAPPE_GANZTAGS, baue_trip

_TAG = datetime(2026, 8, 11, tzinfo=timezone.utc)
_REGEN_VON = _TAG.replace(hour=10)                     # 10:00 UTC
_REGEN_BIS = _REGEN_VON + timedelta(hours=4)           # 14:00 UTC (exklusiv)


def _takt(von: datetime, bis: datetime) -> list[datetime]:
    """Laeufe im Takt `3-58/5` von `von` (volle Stunde) bis exklusiv `bis`."""
    laeufe, at = [], von + timedelta(minutes=3)
    while at < bis:
        laeufe.append(at)
        at += timedelta(minutes=5)
    return laeufe


_TAKT_4H = _takt(_REGEN_VON, _REGEN_BIS)               # 48 Laeufe 10:03..13:58

_ANGELEGT: list[str] = []


@pytest.fixture(autouse=True)
def _aufraeumen():
    _ANGELEGT.clear()
    yield
    for uid in _ANGELEGT:
        clean_uid(uid)


def _uid(tag: str) -> str:
    uid = f"tdd-2851-{tag}-{uuid.uuid4().hex[:6]}"
    _ANGELEGT.append(uid)
    return uid


def _raster(nass, von: datetime, anzahl: int, rate=lambda ts: 2.0):
    """INCA-Raster (15 Min) ab `von`; `nass(ts)` entscheidet, ob ein Frame
    regnet, `rate(ts)` liefert die Rate nasser Frames."""
    def _quelle(lat: float, lon: float) -> list:
        from providers.brightsky import RadarFrame
        return [
            RadarFrame(
                timestamp=von + timedelta(minutes=15 * k),
                precip_mm_h=rate(von + timedelta(minutes=15 * k))
                if nass(von + timedelta(minutes=15 * k)) else 0.0,
            )
            for k in range(anzahl)
        ]
    return _quelle


# Vier Stunden ununterbrochener Regen [10:00, 14:00).
_VIER_STUNDEN_REGEN = _raster(
    lambda ts: _REGEN_VON <= ts < _REGEN_BIS, _REGEN_VON - timedelta(minutes=15), 33,
)

# AC-3: Regen [10:00, 11:00), dann trocken bis 14:30 (> 180 Min nach dem
# letzten nassen Lauf 10:58), neuer Regen [14:30, 15:30).
_NEUBEGINN = _REGEN_VON + timedelta(hours=4, minutes=30)        # 14:30
_ZWEI_EREIGNISSE = _raster(
    lambda ts: (_REGEN_VON <= ts < _REGEN_VON + timedelta(hours=1))
    or (_NEUBEGINN <= ts < _NEUBEGINN + timedelta(hours=1)),
    _REGEN_VON - timedelta(minutes=15), 33,
)
_TAKT_AC3 = _takt(_REGEN_VON, _NEUBEGINN + timedelta(hours=1))

# AC-4: vier Stunden Regen, ab 12:00 Stufensprung maessig -> stark. Die
# Quelle liefert wie das echte Radar nur Frames bis eine Stunde nach "jetzt"
# (Uhr beim Abruf gelesen, Muster #2848) -- sonst saehe schon der Erstalarm
# um 10:03 den Sprung und meldete von Anfang an "stark".
_SPRUNG = _REGEN_VON + timedelta(hours=2)                       # 12:00
_REGEN_MIT_SPRUNG_VOLL = _raster(
    lambda ts: _REGEN_VON <= ts < _REGEN_BIS, _REGEN_VON - timedelta(minutes=15), 33,
    rate=lambda ts: 12.0 if ts >= _SPRUNG else 2.0,
)


def _REGEN_MIT_SPRUNG(lat: float, lon: float) -> list:
    sicht = datetime.now(timezone.utc) + timedelta(minutes=60)
    return [f for f in _REGEN_MIT_SPRUNG_VOLL(lat, lon) if f.timestamp <= sicht]


# ─────────────────────────────── Strecken ───────────────────────────────────


class _TripStrecke:
    """Ein Nutzer, ein Trip (Ganztags-Etappe), EINE Pruefstrecke ueber alle
    Laeufe -- die Kontinuitaet traegt der Datentraeger wie in Produktion."""

    def __init__(self, tag: str, quelle, sperrzeit: int = 0) -> None:
        self.uid = _uid(tag)
        clean_uid(self.uid)
        self.trip = baue_trip(self.uid, ETAPPE_GANZTAGS, at=_REGEN_VON)
        self.trip.alert_cooldown_minutes = sperrzeit
        # Briefing-Zeiten ausserhalb des Messzeitraums (#1594).
        self.trip.report_config.morning_time = time(5, 0)
        self.trip.report_config.evening_time = time(23, 0)
        with freeze_time(_REGEN_VON):
            save_trip(self.trip, self.uid)
        self._quelle = quelle
        self._strecke = AlarmPruefstrecke(user_id=self.uid, settings=settings_email_only())

    @property
    def register_pfad(self) -> Path:
        return get_data_dir(self.uid) / "alert_state" / f"{self.trip.id}.json"

    def lauf(self, at: datetime) -> int:
        return self._strecke.lauf(
            at=at, zweig="radar", trip=self.trip,
            radar_service=RadarNowcastService(frame_source=self._quelle),
        ).triggered_count


class _OrtsvergleichStrecke:
    def __init__(self, tag: str, quelle, sperrzeit: int = 0) -> None:
        self.uid = _uid(tag)
        clean_uid(self.uid)
        self.preset_id = f"cp-{self.uid}"
        with freeze_time(_REGEN_VON):
            write_user_tier(self.uid, "premium")
            save_location(location("loc-2851", "Dauerregen-Ort"), user_id=self.uid)
            write_presets(self.uid, [radar_preset(
                self.preset_id, ["loc-2851"], user_id=self.uid,
                cooldown_minutes=sperrzeit,
            )])
        self._quelle = quelle

    @property
    def register_pfad(self) -> Path:
        return get_data_dir(self.uid) / "alert_state" / f"{self.preset_id}:loc-2851.json"

    def lauf(self, at: datetime) -> int:
        with freeze_time(at):
            reset_radar_cache()
            gesendet = compare_radar_service(
                self.uid, settings_email_only(), self._quelle,
                lambda subject, body: None,
            ).check_all_compare_presets()
        reset_radar_cache()
        return gesendet


_PFADE = {"trip": _TripStrecke, "ortsvergleich": _OrtsvergleichStrecke}


def _alarme(strecke, takt) -> list[datetime]:
    return [at for at in takt for _ in range(strecke.lauf(at))]


def _hhmm(alarme) -> list[str]:
    return [a.strftime("%H:%M") for a in alarme]


def _register(pfad: Path) -> dict:
    return json.loads(pfad.read_text()) if pfad.exists() else {}


def _identitaet(register: dict) -> dict:
    return {k: v for k, v in register.items() if k.startswith("event_identity:")}


# ═══════════════════════ AC-1 / AC-2: genau ein Alarm ═══════════════════════


@pytest.mark.parametrize("sperrzeit", [0, 120])
@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac1_ac2_vier_stunden_dauerregen_genau_ein_alarm(pfad, sperrzeit):
    """AC-1 (Sperrzeit aus) / AC-2 (Standard-Sperrzeit 120): vier Stunden
    ununterbrochener Regen, 48 Laeufe -> genau EIN Alarm. Heute 2 (der
    zweite nach > 180 Min, z. B. 13:08)."""
    strecke = _PFADE[pfad](f"ac1-{pfad}-{sperrzeit}", _VIER_STUNDEN_REGEN, sperrzeit)
    alarme = _alarme(strecke, _TAKT_4H)
    assert alarme and alarme[0] == _TAKT_4H[0], (
        f"AC-1/2 ({pfad}, Sperrzeit {sperrzeit}) Vorbedingung: der erste Lauf "
        f"10:03 meldet den laufenden Regen. Gesendet: {_hhmm(alarme)}."
    )
    assert len(alarme) == 1, (
        f"AC-1/2 ({pfad}, Sperrzeit {sperrzeit}): ununterbrochener Regen ueber "
        f"4 h ist EIN Ereignis -- genau ein Alarm erwartet, gesendet "
        f"{len(alarme)}: {_hhmm(alarme)}."
    )


# ═══════════════════════ AC-3: Neubeginn nach > 3 h ═════════════════════════


@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac3_neubeginn_nach_mehr_als_drei_stunden_pause_alarmiert_neu(pfad):
    """AC-3: Regen 10-11 Uhr, > 3 h trocken, neuer Regen ab 14:30 -> genau
    zwei Alarme, der zweite fuer den Neubeginn (Fehlerrichtung "Alarm bleibt
    aus" darf durch das Fortschreiben nicht entstehen)."""
    strecke = _PFADE[pfad](f"ac3-{pfad}", _ZWEI_EREIGNISSE)
    alarme = _alarme(strecke, _TAKT_AC3)
    assert len(alarme) == 2, (
        f"AC-3 ({pfad}): zwei getrennte Ereignisse -> genau zwei Alarme, "
        f"gesendet {len(alarme)}: {_hhmm(alarme)}."
    )
    assert alarme[1] > _REGEN_VON + timedelta(hours=1), (
        f"AC-3 ({pfad}): der zweite Alarm gehoert zum Neubeginn, nicht zum "
        f"ersten Regen. Gesendet: {_hhmm(alarme)}."
    )


# ═══════════════════════ AC-4: Verschaerfung bricht durch ═══════════════════


@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac4_verschaerfung_waehrend_dauerregen_wird_zugestellt(pfad):
    """AC-4: laufender, bereits gemeldeter Regen springt ab 12:00 von
    maessig auf stark -> der Verschaerfungsalarm kommt (vor 13:00, also NICHT
    erst ueber die 180-Min-Grenze), danach bleibt es bei genau zwei Alarmen.
    Schutzpruefung, darf schon heute gruen sein (Fehlerrichtung "Alarm
    bleibt aus" durch das Fortschreiben)."""
    strecke = _PFADE[pfad](f"ac4-{pfad}", _REGEN_MIT_SPRUNG)
    alarme = _alarme(strecke, _TAKT_4H)
    assert alarme and alarme[0] == _TAKT_4H[0], (
        f"AC-4 ({pfad}) Vorbedingung: Erstalarm 10:03. Gesendet: {_hhmm(alarme)}."
    )
    assert len(alarme) >= 2 and alarme[1] < _REGEN_VON + timedelta(hours=3), (
        f"AC-4 ({pfad}): der Stufensprung muss als Verschaerfung durchbrechen "
        f"(zweiter Alarm vor 13:00). Gesendet: {_hhmm(alarme)}."
    )
    assert len(alarme) == 2, (
        f"AC-4 ({pfad}): nach Erstalarm und Verschaerfung ist das Ereignis "
        f"gemeldet -- genau zwei Alarme, gesendet {len(alarme)}: {_hhmm(alarme)}."
    )


# ═══════════════════════ AC-5: andere Eintraege unberuehrt ══════════════════


@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac5_fortschreiben_laesst_amtliche_und_meldefelder_unveraendert(pfad):
    """AC-5: ein amtlicher Intervall-Eintrag im Register bleibt ueber alle
    unterdrueckten Radar-Laeufe bit-identisch; am Radar-Eintrag bleiben
    `point_at`, `reported_at` (Bezug des Nachtrags #2018) unveraendert --
    fortgeschrieben wird NUR `last_seen_at`."""
    strecke = _PFADE[pfad](f"ac5-{pfad}", _VIER_STUNDEN_REGEN)
    assert strecke.lauf(_TAKT_4H[0]) == 1, f"AC-5 ({pfad}) Vorbedingung: Erstalarm."
    register = _register(strecke.register_pfad)
    radar = _identitaet(register)
    assert len(radar) == 1, f"AC-5 ({pfad}) Vorbedingung: ein Radar-Eintrag, war {radar}."
    radar_key, radar_vorher = next(iter(radar.items()))
    amtlich_key = "event_identity:wet:seg-amtlich:2026-08-11T06:00:00+00:00"
    register[amtlich_key] = {
        "hazard_class": "wet", "segment_ids": ["seg-amtlich"], "severity": "HIGH",
        "source": "official", "point_at": None,
        "window_start": "2026-08-11T06:00:00+00:00",
        "window_end": "2026-08-11T08:00:00+00:00",
        "reported_at": "2026-08-11T06:00:00+00:00",
    }
    strecke.register_pfad.write_text(json.dumps(register))
    amtlich_vorher = json.loads(json.dumps(register[amtlich_key]))

    for at in _TAKT_4H[1:13]:                                   # 10:08..11:03
        strecke.lauf(at)

    nachher = _register(strecke.register_pfad)
    assert nachher.get(amtlich_key) == amtlich_vorher, (
        f"AC-5 ({pfad}): amtlicher Eintrag veraendert: {nachher.get(amtlich_key)}."
    )
    radar_nachher = nachher.get(radar_key, {})
    for feld in ("point_at", "reported_at", "severity", "segment_ids", "source"):
        assert radar_nachher.get(feld) == radar_vorher.get(feld), (
            f"AC-5 ({pfad}): Feld `{feld}` des Radar-Eintrags darf sich nicht "
            f"aendern ({radar_vorher.get(feld)} -> {radar_nachher.get(feld)})."
        )
    assert radar_nachher.get("last_seen_at") == _TAKT_4H[12].isoformat(), (
        f"AC-5 ({pfad}): unterdrueckte Laeufe schreiben `last_seen_at` auf den "
        f"letzten Lauf (11:03) fort, war {radar_nachher.get('last_seen_at')}."
    )


# ═══════════════════════ AC-6: Bestandsdaten / Schreibfehler ════════════════

def _gate_uid(tag: str) -> str:
    uid = _uid(f"gate-{tag}")
    clean_uid(uid)
    return uid


def _nowcast_eintrag(uid: str, entity: str, point_at: datetime) -> str:
    record_event_identity(
        user_id=uid, entity_id=entity, hazard_class="wet", segment_ids=["s1"],
        severity="MODERATE", now=point_at, point_at=point_at,
    )
    return next(iter(_identitaet(AlertStateService(user_id=uid).load(entity))))


def _gate(uid: str, entity: str, point_at: datetime, now: datetime):
    return check_event_identity_gate(
        user_id=uid, entity_id=entity, hazard_class="wet", segment_ids=["s1"],
        severity="MODERATE", now=now, point_at=point_at,
    )


def test_ac6_alteintrag_ohne_last_seen_at_faellt_auf_point_at_zurueck():
    """AC-6: Bestandseintrag ohne `last_seen_at` (bzw. unparsbar) -> Rueckfall
    auf `point_at`: innerhalb 180 Min Duplikat, danach durch -- kein Absturz."""
    uid = _gate_uid("alt")
    key = _nowcast_eintrag(uid, "e1", _REGEN_VON)
    svc = AlertStateService(user_id=uid)
    state = svc.load("e1")
    state[key]["last_seen_at"] = "kein-datum"
    svc.save("e1", state)

    innen = _REGEN_VON + timedelta(minutes=170)
    aussen = _REGEN_VON + timedelta(minutes=190)
    assert _gate(uid, "e1", innen, innen).allowed is False
    assert _gate(uid, "e1", aussen, aussen).allowed is True


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0,
                    reason="root ignoriert Schreibschutz")
def test_ac6_schreibfehler_beim_fortschreiben_bricht_lauf_nicht_ab():
    """AC-6: das Fortschreiben scheitert (Register schreibgeschuetzt) -> kein
    Absturz, der Registerinhalt bleibt, ein fremder faelliger Alarm (anderer
    Nutzer) wird unbeeintraechtigt zugestellt."""
    strecke = _TripStrecke("ac6-schreib", _VIER_STUNDEN_REGEN)
    assert strecke.lauf(_TAKT_4H[0]) == 1
    verzeichnis = strecke.register_pfad.parent
    vorher = strecke.register_pfad.read_text()
    alter_modus = verzeichnis.stat().st_mode
    os.chmod(strecke.register_pfad, stat.S_IRUSR)
    os.chmod(verzeichnis, stat.S_IRUSR | stat.S_IXUSR)
    try:
        assert strecke.lauf(_TAKT_4H[1]) == 0
        alert_gate.touch_event_identity(
            user_id=strecke.uid, entity_id=strecke.trip.id,
            key=next(iter(_identitaet(json.loads(vorher)))), now=_TAKT_4H[2],
        )
    finally:
        os.chmod(verzeichnis, alter_modus)
        os.chmod(strecke.register_pfad, stat.S_IRUSR | stat.S_IWUSR)
    assert strecke.register_pfad.read_text() == vorher
    assert _TripStrecke("ac6-andere", _VIER_STUNDEN_REGEN).lauf(_TAKT_4H[1]) == 1


# ═══════════════════════ AC-7: Mandantentrennung ════════════════════════════


@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac7_zwei_nutzer_fortschreiben_bleibt_beim_eigenen_nutzer(pfad):
    """AC-7: Nutzer A und B, gleicher Dauerregen. A's unterdrueckte Laeufe
    aendern B's Register nicht; B wird eigenstaendig genau einmal alarmiert."""
    a = _PFADE[pfad](f"ac7a-{pfad}", _VIER_STUNDEN_REGEN)
    b = _PFADE[pfad](f"ac7b-{pfad}", _VIER_STUNDEN_REGEN)
    assert b.lauf(_TAKT_4H[0]) == 1, f"AC-7 ({pfad}) Vorbedingung: B Erstalarm."
    b_vorher = b.register_pfad.read_text()

    alarme_a = _alarme(a, _TAKT_4H)
    assert b.register_pfad.read_text() == b_vorher, (
        f"AC-7 ({pfad}): Laeufe von A haben das Register von B veraendert."
    )
    a_reg = _identitaet(_register(a.register_pfad))
    assert any("last_seen_at" in e for e in a_reg.values()), (
        f"AC-7 ({pfad}): A's unterdrueckte Laeufe schreiben in A's Register fort."
    )
    alarme_b = [_TAKT_4H[0]] + _alarme(b, _TAKT_4H[1:])
    assert (len(alarme_a), len(alarme_b)) == (1, 1), (
        f"AC-7 ({pfad}): je Nutzer genau ein Alarm, A {_hhmm(alarme_a)}, "
        f"B {_hhmm(alarme_b)}."
    )


# ═══════════════════════ AC-8: Gate liest, Touch schreibt ═══════════════════


def test_ac8_gate_bleibt_reiner_lesevorgang_und_liefert_match_key():
    """AC-8: ein unterdrueckender Gate-Aufruf veraendert das Register nicht
    und nennt den Schluessel des Treffers (`match_key`)."""
    uid = _gate_uid("lesen")
    key = _nowcast_eintrag(uid, "e1", _REGEN_VON)
    pfad = get_data_dir(uid) / "alert_state" / "e1.json"
    vorher = pfad.read_text()
    at = _REGEN_VON + timedelta(minutes=30)
    ergebnis = _gate(uid, "e1", at, at)
    assert ergebnis.allowed is False
    assert pfad.read_text() == vorher, "AC-8: Gate-Aufruf hat das Register veraendert."
    assert ergebnis.match_key == key, (
        f"AC-8: GateResult.match_key muss den Treffer nennen ({key}), war "
        f"{getattr(ergebnis, 'match_key', '<fehlt>')}."
    )


def test_ac8_touch_schreibt_nur_vorwaerts_und_traegt_den_anker():
    """AC-8: `touch_event_identity` setzt `last_seen_at` nur vorwaerts; der
    fortgeschriebene Anker haelt das Ereignis ueber 180 Min ab `point_at`
    hinaus zusammen (bis 180 Min ab `last_seen_at`)."""
    uid = _gate_uid("touch")
    key = _nowcast_eintrag(uid, "e1", _REGEN_VON)
    spaeter = _REGEN_VON + timedelta(minutes=150)
    alert_gate.touch_event_identity(user_id=uid, entity_id="e1", key=key, now=spaeter)
    alert_gate.touch_event_identity(
        user_id=uid, entity_id="e1", key=key, now=_REGEN_VON + timedelta(minutes=60),
    )
    eintrag = AlertStateService(user_id=uid).load("e1")[key]
    assert eintrag["last_seen_at"] == spaeter.isoformat(), (
        f"AC-8: nur vorwaerts, erwartet {spaeter.isoformat()}, war {eintrag.get('last_seen_at')}."
    )
    assert eintrag["point_at"] == _REGEN_VON.isoformat()
    innen = spaeter + timedelta(minutes=170)                    # 320 Min nach point_at
    assert _gate(uid, "e1", innen, innen).allowed is False, (
        "AC-8: innerhalb 180 Min nach `last_seen_at` ist es dasselbe Ereignis."
    )
    aussen = spaeter + timedelta(minutes=190)
    assert _gate(uid, "e1", aussen, aussen).allowed is True, (
        "AC-8: mehr als 180 Min nach `last_seen_at` ist es ein neues Ereignis."
    )


def test_ac8_touch_ignoriert_amtliche_und_fehlende_eintraege():
    """AC-8: nur `source == "nowcast"` wird fortgeschrieben; ein amtlicher
    Eintrag bleibt bit-identisch, ein unbekannter Schluessel legt nichts an."""
    uid = _gate_uid("amtlich")
    record_event_identity(
        user_id=uid, entity_id="e1", hazard_class="wet", segment_ids=["s1"],
        severity="HIGH", now=_REGEN_VON,
        window_start=_REGEN_VON, window_end=_REGEN_VON + timedelta(hours=2),
    )
    svc = AlertStateService(user_id=uid)
    vorher = svc.load("e1")
    key = next(iter(_identitaet(vorher)))
    alert_gate.touch_event_identity(
        user_id=uid, entity_id="e1", key=key, now=_REGEN_VON + timedelta(hours=1),
    )
    alert_gate.touch_event_identity(
        user_id=uid, entity_id="e1", key="event_identity:wet:s1:gibt-es-nicht",
        now=_REGEN_VON + timedelta(hours=1),
    )
    assert svc.load("e1") == vorher, "AC-8: amtlicher/fehlender Eintrag veraendert."


# ═══════════════ AC-6: Nicht-OSError beim Fortschreiben (F001) ══════════════


def _wirf_runtime(*args, **kwargs):
    raise RuntimeError("tdd-2851: Fortschreiben gescheitert")


@pytest.mark.parametrize("methode", ["load", "save"])
def test_ac6_touch_schluckt_nicht_oserror_aus_dem_register(monkeypatch, methode):
    """AC-6: wirft das Register beim Fortschreiben einen Nicht-OSError
    (RuntimeError aus `load` bzw. `save`), wirft `touch_event_identity`
    nicht weiter -- der Lauf bleibt unbeeintraechtigt; der Registerinhalt
    bleibt unveraendert."""
    uid = _gate_uid(f"rt-{methode}")
    key = _nowcast_eintrag(uid, "e1", _REGEN_VON)
    pfad = get_data_dir(uid) / "alert_state" / "e1.json"
    vorher = pfad.read_text()
    monkeypatch.setattr(AlertStateService, methode, _wirf_runtime)
    alert_gate.touch_event_identity(
        user_id=uid, entity_id="e1", key=key, now=_REGEN_VON + timedelta(minutes=30),
    )
    monkeypatch.undo()
    assert pfad.read_text() == vorher, (
        f"AC-6: gescheitertes Fortschreiben ({methode}) hat das Register veraendert."
    )


_VERBRAUCHER = {"trip": "services.trip_alert", "ortsvergleich": "services.compare_radar_alert"}


def _unterdrueckt(uid: str) -> list[dict]:
    pfad = get_data_dir(uid) / "alert_log.json"
    eintraege = json.loads(pfad.read_text()).get("not_delivered", []) if pfad.exists() else []
    return [
        e for e in eintraege
        if any(c.get("reason") == "event_duplicate" for c in e.get("channels_not_sent", []))
    ]


@pytest.mark.parametrize("pfad", sorted(_PFADE))
def test_ac6_werfendes_fortschreiben_bricht_lauf_nicht_ab(monkeypatch, pfad):
    """AC-6, dort wo es WIRKT: wirft das Fortschreiben im verbrauchenden
    Modul einen Nicht-OSError, bricht der Lauf nicht ab -- die Unterdrueckung
    wird weiter protokolliert, und ein faelliger Alarm (anderer Nutzer) wird
    unbeeintraechtigt zugestellt."""
    import importlib
    monkeypatch.setattr(
        importlib.import_module(_VERBRAUCHER[pfad]), "touch_event_identity", _wirf_runtime,
    )
    strecke = _PFADE[pfad](f"ac6-rt-{pfad}", _VIER_STUNDEN_REGEN)
    assert strecke.lauf(_TAKT_4H[0]) == 1, f"AC-6 ({pfad}) Vorbedingung: Erstalarm."
    assert strecke.lauf(_TAKT_4H[1]) == 0, f"AC-6 ({pfad}): Duplikat bleibt unterdrueckt."
    assert len(_unterdrueckt(strecke.uid)) == 1, (
        f"AC-6 ({pfad}): trotz werfendem Fortschreiben muss die Unterdrueckung "
        f"protokolliert werden, war {_unterdrueckt(strecke.uid)}."
    )
    assert _PFADE[pfad](f"ac6-rt-andere-{pfad}", _VIER_STUNDEN_REGEN).lauf(_TAKT_4H[1]) == 1, (
        f"AC-6 ({pfad}): ein faelliger Alarm eines anderen Nutzers bleibt unbeeintraechtigt."
    )


# ═════════════ AC-5: Nachtrag zitiert die urspruengliche Meldung ════════════

# Fuenf Stunden Regen [10:00, 15:00), Stufensprung maessig -> stark erst ab
# 14:15. Sichtweite der Quelle eine Stunde (Muster `_REGEN_MIT_SPRUNG`): die
# Verschaerfung wird erst im Lauf 13:18 sichtbar -- MEHR als 180 Min nach dem
# Erstalarm 10:03, also erst nach durchgehend unterdrueckten Laeufen.
_NACHTRAG_ENDE = _REGEN_VON + timedelta(hours=5)                # 15:00
_NACHTRAG_SPRUNG = _REGEN_VON + timedelta(hours=4, minutes=15)  # 14:15
_NACHTRAG_VOLL = _raster(
    lambda ts: _REGEN_VON <= ts < _NACHTRAG_ENDE, _REGEN_VON - timedelta(minutes=15), 37,
    rate=lambda ts: 12.0 if ts >= _NACHTRAG_SPRUNG else 2.0,
)


def _REGEN_MIT_SPAETEM_SPRUNG(lat: float, lon: float) -> list:
    sicht = datetime.now(timezone.utc) + timedelta(minutes=60)
    return [f for f in _NACHTRAG_VOLL(lat, lon) if f.timestamp <= sicht]


_TAKT_5H = _takt(_REGEN_VON, _NACHTRAG_ENDE)                    # 10:03..14:58
_VORGAENGER_GEMELDET = _REGEN_VON + timedelta(minutes=5)        # 10:05
_NACHTRAG_ZEILE = {
    "official": "Ergänzung zur amtlichen Warnung von 10:05",
    "deviation": "Ergänzung zur gemeldeten Wetterabweichung von 10:05",
}


@pytest.mark.parametrize("quelle", sorted(_NACHTRAG_ZEILE))
def test_ac5_nachtrag_nach_fortschreibenden_laeufen_zitiert_urspruengliche_meldung(quelle):
    """AC-5, dort wo es WIRKT (zugestellter Nachtragstext): Erstalarm Radar
    10:03; um 10:05 wird eine amtliche Warnung bzw. eine Wetterabweichung
    gemeldet (Fenster ab 13:30 -- ueberlappt den Radar-Punkt erst ab dem Lauf
    10:33). Die Laeufe 10:08..10:28 treffen NUR den Radar-Eintrag und
    schreiben dessen Anker fort; danach unterdrueckt der Vorgaenger 10:05 bis
    13:13. Die Verschaerfung (13:18, > 180 Min nach dem Erstalarm) kommt als
    Nachtrag und zitiert den Vorgaenger mit 10:05 -- nicht die Uhrzeit eines
    spaeteren Laufs.

    Warum dieser Ablauf: ein Nachtrag (#2018) entsteht laut
    `check_event_identity_gate` NUR in der Richtung "amtlich/Abweichung
    zuerst, Radar danach" (`addendum_direction`); einen Radar-Vorgaenger
    zitiert kein Nachtrag (Radar -> Radar ist die Mengen-Verschaerfung #2848).
    Der Bezug haengt aber am fortgeschriebenen Radar-Eintrag: bei gleicher
    Dringlichkeit waehlt `_find_matching_entry` den JUENGSTEN `reported_at`.
    Ueberschriebe das Fortschreiben `reported_at`, gewaenne der Radar-Eintrag
    (10:28) gegen den Vorgaenger (10:05) -- der Nachtrag entfiele bzw.
    zitierte nicht mehr die urspruengliche Meldung.

    Nur Trip: der Ortsvergleich-Radar-Pfad (`compare_radar_alert.py`) wertet
    `is_addendum` nicht aus und rendert keinen Nachtragstext."""
    strecke = _TripStrecke(f"ac5-nachtrag-{quelle}", _REGEN_MIT_SPAETEM_SPRUNG)

    def _lauf(at: datetime):
        return strecke._strecke.lauf(
            at=at, zweig="radar", trip=strecke.trip,
            radar_service=RadarNowcastService(frame_source=strecke._quelle),
        )

    assert _lauf(_TAKT_5H[0]).triggered_count == 1, "AC-5 Vorbedingung: Erstalarm 10:03."
    record_event_identity(
        user_id=strecke.uid, entity_id=strecke.trip.id, hazard_class="wet",
        segment_ids=["1"], severity="MODERATE", now=_VORGAENGER_GEMELDET,
        window_start=_REGEN_VON + timedelta(hours=3, minutes=30),
        window_end=_REGEN_VON + timedelta(hours=7),
        source=quelle if quelle == "deviation" else None,
    )

    zugestellt = []
    for at in _TAKT_5H[1:]:
        ergebnis = _lauf(at)
        if ergebnis.triggered_count:
            zugestellt.append((at, ergebnis))
            break

    assert zugestellt and zugestellt[0][0] > _TAKT_5H[0] + timedelta(minutes=180), (
        f"AC-5 ({quelle}) Vorbedingung: die Verschaerfung kommt erst nach mehr "
        f"als 180 Min unterdrueckter Laeufe, zugestellt: {[z[0] for z in zugestellt]}."
    )
    at, ergebnis = zugestellt[0]
    texte = [body for _subject, body in ergebnis.mail] + list(ergebnis.telegram)
    assert any(_NACHTRAG_ZEILE[quelle] in text for text in texte), (
        f"AC-5 ({quelle}): der Nachtrag ({at:%H:%M}) muss die urspruengliche "
        f"Meldung zitieren ({_NACHTRAG_ZEILE[quelle]!r}); zugestellt: {texte}."
    )
    radar = [e for e in _identitaet(_register(strecke.register_pfad)).values()
             if e.get("source") == "nowcast" and e.get("point_at") == _TAKT_5H[0].isoformat()]
    assert radar and radar[0].get("last_seen_at") == _TAKT_5H[5].isoformat(), (
        f"AC-5 ({quelle}): die Laeufe 10:08..10:28 schreiben den "
        f"Radar-Anker fort (bis 10:28), Eintrag war {radar}."
    )
