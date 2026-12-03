"""TDD RED -- Alarm-Ampel: Testluecken und Label-Kuerzung (Issue #2868,
Nebenbefunde F401-F403 aus #2860).

SPEC: docs/specs/modules/fix_2868_ampel_testluecken.md (AC-1 bis AC-5)

AC-1/AC-2/AC-4/AC-5 laufen ueber den echten Trip-Einstieg gegen die echten
Kanal-Ausgaenge (``tests/helpers/kanal_fake_transporte.py``: lokale
HTTP-Gegenstellen, skriptbare SMTP-Gegenstelle) und das echte
Alarm-Protokoll. Ausnahme mit Grund: AC-3 (Richtung der Seite „stufe") ist
heute ohne Nutzerwirkung, weil keine Stufen-Groesse eine Sprung-Schwelle hat;
die Richtung wird daher direkt an ``_art()`` mit einem synthetischen Feld
gemessen (Spec AC-3).

Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import email as email_mod
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.loader import get_data_dir
from tests.helpers.alert_log_fixtures import weather
from tests.helpers.kanal_fake_transporte import KanalRig, kanal_auswahl, premium_profil_schreiben
from tests.tdd.test_alarm_ampel_randpfade import _alarm_eintraege, _trip, _trip_lauf


def _uid(tag: str) -> str:
    return f"tdd-2868-{tag}-{uuid.uuid4().hex[:6]}"


@pytest.fixture
def rig(monkeypatch):
    r = KanalRig(monkeypatch)
    yield r
    r.stoppen()


# ═══════════ AC-1 / F401 — Sprung-Schwelle Temperatur oben = 6 °C ════════════
#
# Eigene Grenzen (gelb 20, orange 25, rot 40), damit Bezug und Neuwert beide
# in Orange liegen; in der Vorlage „allgemein" ist Orange nur 3 °C breit.

def _temp_trip(trip_id: str):
    trip = _trip(trip_id, alarm_ab={"temperature": "orange"}, metrics=("temperature",))
    trip.display_config.ampel["metrics"]["temperature"]["upper"] = {
        "yellow": 20, "orange": 25, "red": 40,
    }
    return trip


def test_ac1_temperatur_oben_plus_5_bleibt_stumm():
    """AC-1 GIVEN Tageshoechst „Alarm ab Orange", Bezug 26 °C (orange) /
    WHEN der Neuwert 31 °C ist (+5, weiter orange) / THEN kein Alarm."""
    uid = _uid("t5")
    mails = _trip_lauf(uid, _temp_trip("trip-2868-t5"),
                       {"temp_max_c": 26.0}, {"temp_max_c": 31.0})
    assert mails == [], f"+5 °C unter der Sprung-Schwelle darf nicht melden: {mails}"
    assert _alarm_eintraege(uid) == [], _alarm_eintraege(uid)


def test_ac1_temperatur_oben_plus_6_meldet_sprung():
    """AC-1 GIVEN dieselbe Lage / WHEN der Neuwert 32 °C ist (+6, weiter
    orange) / THEN genau ein Sprung-Alarm („weiter orange, großer Sprung")."""
    uid = _uid("t6")
    mails = _trip_lauf(uid, _temp_trip("trip-2868-t6"),
                       {"temp_max_c": 26.0}, {"temp_max_c": 32.0})
    assert len(mails) == 1, mails
    assert "weiter orange, großer Sprung" in mails[0][1], mails[0][1]
    assert len(_alarm_eintraege(uid)) == 1, _alarm_eintraege(uid)


# ═══════════ AC-2 / F402 — Verschaerfung auf Gelb = Dringlichkeit gering ═════

def test_ac2_verschaerfung_auf_gelb_hat_dringlichkeit_gering():
    """AC-2 GIVEN Boeen „Alarm ab Gelb" / WHEN eine Verschaerfung gruen ->
    gelb (20 -> 35 km/h) ueber den echten Trip-Einstieg / THEN steht im
    Alarm-Protokoll die Dringlichkeit „gering" (``ChangeSeverity.MINOR``),
    nicht die von Orange oder Rot."""
    uid = _uid("gelb")
    trip = _trip("trip-2868-gelb", alarm_ab={"gust": "yellow"}, metrics=("gust",))
    mails = _trip_lauf(uid, trip, {"gust_max_kmh": 20.0}, {"gust_max_kmh": 35.0})
    assert len(mails) == 1 and "von grün auf gelb verschärft" in mails[0][1], mails
    eintraege = _alarm_eintraege(uid)
    assert len(eintraege) == 1, eintraege
    # Das Protokoll fuehrt MINOR als „LOW" (MODERATE -> „MODERATE", MAJOR -> „HIGH").
    assert eintraege[0]["severity"] == "LOW", eintraege[0]


# ═══════════ AC-3 / F403 — Richtung im Sprung-Zweig fuer Seite „stufe" ═══════

def _feld(seite: str):
    from services.ampel_alarm import AmpelFeld

    return AmpelFeld("thunder", "thunder_level_max", seite, None, 1.0)


def test_ac3_stufe_anstieg_ist_sprung():
    """AC-3 GIVEN Stufen-Feld mit Sprung-Schwelle 1, Rang orange gleich und
    im Alarmbereich / WHEN die Stufe von 1 auf 2 steigt / THEN „sprung"."""
    from services.ampel_alarm import _art

    assert _art(_feld("stufe"), 2, (1.0, 2), (2.0, 2)) == "sprung"


def test_ac3_stufe_rueckgang_ist_nie_sprung():
    """AC-3 GIVEN dasselbe Feld / WHEN die Stufe von 2 auf 1 faellt / THEN
    kein Ereignis (ein Rueckgang ist keine Verschlechterung)."""
    from services.ampel_alarm import _art

    assert _art(_feld("stufe"), 2, (2.0, 2), (1.0, 2)) is None


def test_ac3_seite_unten_behaelt_ihre_richtung():
    """AC-3 Gegenprobe GIVEN Feld mit Seite „unten" / WHEN der Wert faellt
    bzw. steigt / THEN Rueckgang = Sprung, Anstieg = kein Ereignis."""
    from services.ampel_alarm import _art

    assert _art(_feld("unten"), 2, (2.0, 2), (1.0, 2)) == "sprung"
    assert _art(_feld("unten"), 2, (1.0, 2), (2.0, 2)) is None


# ═══════════ AC-4 / AC-5 — Niederschlag ausgeschrieben im Ampel-Satz ═════════

# (alt, neu, Satzanfang DE, Satzanfang EN)
_NIEDERSCHLAG = {
    "gestiegen": (2.0, 6.0, "Niederschlag von gelb auf orange verschärft",
                  "Precipitation worsened from yellow to orange"),
    "sprung": (11.0, 22.0, "Niederschlag weiter rot, großer Sprung",
               "Precipitation still red, large jump"),
    "entwarnung": (6.0, 2.0, "Entwarnung Niederschlag: von orange auf gelb",
                   "All clear Precipitation: eased from orange to yellow"),
}


def _kanal_lauf(rig: KanalRig, lang: str, alt: float, neu: float) -> dict[str, str]:
    """Niederschlag „Alarm ab Orange" ueber alle vier echten Kanal-Ausgaenge."""
    from services.trip_alert import TripAlertService

    uid = _uid(f"ns-{lang}")
    jetzt = datetime.now(timezone.utc)
    premium_profil_schreiben(uid, reply_at=jetzt - timedelta(minutes=5))
    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["language"] = lang
    pfad.write_text(json.dumps(profil))
    trip = _trip(f"trip-2868-ns-{lang}", alarm_ab={"precipitation": "orange"},
                 metrics=("precipitation",))
    trip.alert_channels = kanal_auswahl("email", "telegram", "sms", "premium_sms")
    trip.alert_channel_thresholds = {"sms": "LOW", "premium_sms": "LOW"}
    TripAlertService(
        settings=rig.settings(premium_reply_at=jetzt - timedelta(minutes=5)),
        user_id=uid, throttle_hours=0,
    ).check_and_send_alerts(trip, [weather(1, precip_sum_mm=alt)],
                            fresh_weather=[weather(1, precip_sum_mm=neu)])
    texte: dict[str, str] = {}
    for kanal in ("sms", "premium_sms", "telegram"):
        assert rig.angenommen[kanal], f"{kanal} nicht zugestellt: {rig!r}"
        texte[kanal] = rig.angenommen[kanal][-1]["text"]
    assert rig.angenommen["email"], f"E-Mail nicht zugestellt: {rig!r}"
    nachricht = email_mod.message_from_string(rig.angenommen["email"][-1]["roh"])
    texte["betreff"] = str(email_mod.header.make_header(
        email_mod.header.decode_header(nachricht["Subject"])))
    texte["email"] = next(
        teil.get_payload(decode=True).decode()
        for teil in nachricht.walk() if teil.get_content_type() == "text/plain"
    )
    return texte


@pytest.mark.parametrize("fall", sorted(_NIEDERSCHLAG))
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_ampel_satz_nennt_niederschlag_ausgeschrieben(rig, fall, lang):
    """AC-4 GIVEN ein Niederschlag-Ereignis (gestiegen, Sprung, Entwarnung) /
    WHEN der Alarm per E-Mail und Telegram zugestellt wird (DE und EN) / THEN
    heisst die Groesse im Ampel-Satz „Niederschlag" bzw. „Precipitation",
    die Kurzform „Niedersch …"/„Precip …" steht in keinem Ampel-Satz."""
    alt, neu, satz_de, satz_en = _NIEDERSCHLAG[fall]
    texte = _kanal_lauf(rig, lang, alt, neu)
    satz = satz_de if lang == "de" else satz_en
    kurz = satz.replace("Niederschlag", "Niedersch").replace("Precipitation", "Precip")
    for kanal in ("email", "telegram"):
        assert satz in texte[kanal], (kanal, texte[kanal])
        assert kurz not in texte[kanal], (kanal, texte[kanal])


def test_ac5_sms_und_betreff_behalten_die_kurzform(rig):
    """AC-5 GIVEN dasselbe Niederschlag-Ereignis (gelb -> orange, DE) / WHEN
    SMS, Premium-SMS und Betreff gerendert werden / THEN bleibt dort, wo die
    Groesse genannt wird, die Kurzform (Zeichenbudget): „Niedersch" und kein
    „Niederschlag" in SMS, Premium-SMS und Betreff."""
    texte = _kanal_lauf(rig, "de", 2.0, 6.0)
    assert "Niederschlag" in texte["email"], texte["email"]  # Kontrolle: Lauf greift
    for kanal in ("sms", "premium_sms", "betreff"):
        assert "Niederschlag" not in texte[kanal], (kanal, texte[kanal])
    # Die SMS nennen die Groesse nur als Protokoll-Token „R", der Betreff als
    # Kurzform „Niedersch" (F001: ein ganz fehlendes Label faellt hier auf).
    assert "Niedersch" in texte["betreff"], texte["betreff"]
    for kanal in ("sms", "premium_sms"):
        assert "R2->6:Y>O" in texte[kanal], (kanal, texte[kanal])
