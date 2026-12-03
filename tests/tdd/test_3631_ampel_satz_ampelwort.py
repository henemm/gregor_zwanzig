"""TDD RED -- Ampel-Satz im Abweichungs-Alarm nennt das Ampelwort (Issue #3631).

SPEC: docs/specs/modules/fix_3631_ampel_satz_ampelwort.md (AC-1 bis AC-3,
AC-5, AC-6, AC-8, AC-9; AC-4 und AC-7 stehen in den mitgezogenen
Bestandstests).

PO-Entscheidung 03.12.2026 „Ampelwort für alle": Verschaerfung heisst
„verschärft"/„worsened", Entwarnung „entspannt"/„eased" -- auch bei Metriken
mit unterer Grenze (Tagestief, Sicht), wo „gestiegen" dem Zahlenpaar
widersprach („Tagestief von grün auf orange gestiegen: 5,0 °C → −4,0 °C").

Gemessen wird am echten Kanal-Ausgang (``tests/helpers/kanal_fake_transporte``):
E-Mail Klartext und HTML, Telegram „rich", SMS, Premium-SMS. Der
Orts-Vergleich laeuft ueber den echten Einstieg ``check_all_compare_presets``
mit der Mail-Naht ``mail_sink``. Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import email as email_mod
import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.loader import save_location
from app.user import SavedLocation

from tests.helpers.alert_log_fixtures import (
    LAT, LON, clean_compare_user, compare_data_root, settings_email_only, weather,
)
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.kanal_fake_transporte import KanalRig, kanal_auswahl, premium_profil_schreiben
from tests.tdd.test_alarm_ampel_randpfade import _Quelle, _ampel, _profil, _trip

# Alte Richtungswoerter des Ampel-Satzes -- duerfen nirgends mehr stehen.
_ALT = {"de": ("gestiegen", "zurückgegangen"), "en": ("rose", "back from")}

# Vorlage „Alpen-Trekking": Tagestief unten rot < -10 / orange < -3 / gelb < 2.
_TAGESTIEF_TEMPLATE = "alpen-trekking"
_TAGESTIEF_VERSCHAERFUNG = {
    "de": "Tagestief von grün auf orange verschärft: 5,0 °C → −4,0 °C",
    "en": "Daily low worsened from green to orange: ",
}
_TAGESTIEF_ENTWARNUNG = {
    "de": "Entwarnung Tagestief: von orange auf grün entspannt (−4,0 °C → 5,0 °C)",
    "en": "All clear Daily low: eased from orange to green (",
}


@pytest.fixture
def rig(monkeypatch):
    r = KanalRig(monkeypatch)
    yield r
    r.stoppen()


def _uid(tag: str) -> str:
    return f"tdd-3631-{tag}-{uuid.uuid4().hex[:6]}"


def _tagestief_trip(trip_id: str):
    trip = _trip(trip_id, alarm_ab={"temperature": "orange"}, metrics=("temperature",))
    trip.display_config.ampel = _ampel({"temperature": "orange"}, template=_TAGESTIEF_TEMPLATE)
    trip.alert_channels = kanal_auswahl("email", "telegram", "sms", "premium_sms")
    return trip


def _sicht_trip(trip_id: str):
    # Vorlage „Allgemein": Sicht unten rot < 500 / orange < 1000 / gelb < 2000 m.
    trip = _trip(trip_id, alarm_ab={"visibility": "yellow"}, metrics=("visibility",))
    trip.alert_channels = kanal_auswahl("email", "telegram", "sms", "premium_sms")
    return trip


def _lauf(rig: KanalRig, lang: str, trip, alt: dict, neu: dict) -> dict[str, str]:
    """Ein Alarm-Lauf ueber den echten Trip-Einstieg; was am Draht ankommt."""
    from services.trip_alert import TripAlertService

    uid = _uid(lang)
    jetzt = datetime.now(timezone.utc)
    premium_profil_schreiben(uid, reply_at=jetzt - timedelta(minutes=5))
    _profil(uid, lang)
    TripAlertService(
        settings=rig.settings(premium_reply_at=jetzt - timedelta(minutes=5)),
        user_id=uid, throttle_hours=0,
    ).check_and_send_alerts(trip, [weather(1, **alt)], fresh_weather=[weather(1, **neu)])
    texte: dict[str, str] = {}
    for kanal in ("telegram", "sms", "premium_sms"):
        assert rig.angenommen[kanal], f"{kanal} nicht zugestellt: {rig!r}"
        texte[kanal] = rig.angenommen[kanal][-1]["text"]
    assert rig.angenommen["email"], f"E-Mail nicht zugestellt: {rig!r}"
    nachricht = email_mod.message_from_string(rig.angenommen["email"][-1]["roh"])
    for teil in nachricht.walk():
        if teil.get_content_type() == "text/plain":
            texte["email"] = teil.get_payload(decode=True).decode()
        elif teil.get_content_type() == "text/html":
            texte["html"] = teil.get_payload(decode=True).decode()
    assert "email" in texte and "html" in texte, f"Mail ohne Klartext/HTML: {rig!r}"
    return texte


def _ohne_tags(html: str) -> str:
    """HTML auf sichtbaren Text reduzieren (Satz kann ueber Tags laufen)."""
    import html as html_mod

    return html_mod.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))


def _satz_in_text_und_html(texte: dict[str, str], satz: str, lang: str) -> None:
    for kanal in ("email", "telegram"):
        assert satz in texte[kanal], f"{kanal}/{lang}: {satz!r} fehlt in {texte[kanal]!r}"
    assert satz in _ohne_tags(texte["html"]) or satz in texte["html"], (
        f"html/{lang}: {satz!r} fehlt in {_ohne_tags(texte['html'])!r}")
    for kanal in ("email", "telegram", "html"):
        for wort in _ALT[lang]:
            assert wort not in texte[kanal], f"{kanal}/{lang}: altes Wort {wort!r} in {texte[kanal]!r}"


# ═══════ AC-1 / AC-2 — Tagestief-Verschaerfung (untere Grenze), DE und EN ═════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_ac2_tagestief_verschaerfung_heisst_verschaerft(rig, lang):
    """AC-1/AC-2 GIVEN Trip, Tagestief faellt von 5,0 °C (gruen) auf −4,0 °C
    (orange) / WHEN der Alarm ueber den echten Mail- und Telegram-Ausgang
    zugestellt wird / THEN lautet der Satz „Tagestief von grün auf orange
    verschärft: 5,0 °C → −4,0 °C" bzw. „Daily low worsened from green to
    orange: …" -- in Mail (Klartext, HTML) und Telegram rich, ohne
    „gestiegen"/„rose"."""
    texte = _lauf(rig, lang, _tagestief_trip(f"trip-tt-v-{lang}"),
                  {"temp_min_c": 5.0}, {"temp_min_c": -4.0})
    _satz_in_text_und_html(texte, _TAGESTIEF_VERSCHAERFUNG[lang], lang)


# ═══════ AC-3 — Tagestief-Entwarnung, DE und EN ═══════════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_tagestief_entwarnung_heisst_entspannt(rig, lang):
    """AC-3 GIVEN Tagestief steigt von −4,0 °C (orange) auf 5,0 °C (gruen) /
    WHEN die Entwarnung zugestellt wird / THEN „Entwarnung Tagestief: von
    orange auf grün entspannt (−4,0 °C → 5,0 °C)" bzw. „All clear Daily low:
    eased from orange to green (…)", Praefix bleibt, ohne „zurückgegangen"
    und „back from"."""
    texte = _lauf(rig, lang, _tagestief_trip(f"trip-tt-e-{lang}"),
                  {"temp_min_c": -4.0}, {"temp_min_c": 5.0})
    _satz_in_text_und_html(texte, _TAGESTIEF_ENTWARNUNG[lang], lang)


# ═══════ AC-5 — Sicht (untere Grenze) hin und zurueck, DE ═════════════════════

@pytest.mark.parametrize("alt,neu,satz", [
    (3000.0, 1500.0, "Sicht von grün auf gelb verschärft: "),
    (1500.0, 3000.0, "Entwarnung Sicht: von gelb auf grün entspannt ("),
])
def test_ac5_sicht_verschaerft_und_entspannt(rig, alt, neu, satz):
    """AC-5 GIVEN Sicht „Alarm ab Gelb" (Allgemein: gelb < 2000 m) / WHEN die
    Sicht von 3000 auf 1500 m faellt bzw. zurueck steigt / THEN Mail und
    Telegram rich nennen „verschärft" bzw. „entspannt", kein „gestiegen"
    und kein „zurückgegangen"."""
    texte = _lauf(rig, "de", _sicht_trip("trip-sicht"),
                  {"visibility_min_m": alt}, {"visibility_min_m": neu})
    _satz_in_text_und_html(texte, satz, "de")


# ═══════ AC-6 — SMS-Familie traegt weiter nur das Token ═══════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall,alt,neu,token", [
    ("tagestief", {"temp_min_c": 5.0}, {"temp_min_c": -4.0}, ":G>O"),
    ("tagestief-ew", {"temp_min_c": -4.0}, {"temp_min_c": 5.0}, ":O>G"),
    ("sicht", {"visibility_min_m": 3000.0}, {"visibility_min_m": 1500.0}, ":G>Y"),
])
def test_ac6_sms_familie_bleibt_beim_token(rig, lang, fall, alt, neu, token):
    """AC-6 Regressionsschutz GIVEN Tagestief bzw. Sicht mit Stufenwechsel /
    WHEN SMS und Premium-SMS (und damit die Telegram-Kurzform, sie sendet
    den SMS-Text) zugestellt werden / THEN tragen sie das Token ``:X>Y`` und
    keines der Ampelwoerter, alt oder neu."""
    trip = _sicht_trip(f"trip-{fall}") if fall == "sicht" else _tagestief_trip(f"trip-{fall}")
    texte = _lauf(rig, lang, trip, alt, neu)
    for kanal in ("sms", "premium_sms"):
        text = texte[kanal]
        assert token in text, f"{kanal}/{lang}: Token {token!r} fehlt in {text!r}"
        for wort in ("verschärft", "entspannt", "worsened", "eased", *_ALT["de"], *_ALT["en"]):
            assert wort not in text, f"{kanal}/{lang}: Wort {wort!r} in {text!r}"


# ═══════ AC-8 — Katalog-Ausgabe aller drei Ampel-Saetze ═══════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_ampel_saetze_ohne_richtungswort_sprung_unveraendert(lang):
    """AC-8 GIVEN die drei Ampel-Saetze (Verschaerfung, Sprung, Entwarnung) /
    WHEN sie ueber ``t()`` mit Beispielwerten gerendert werden / THEN steht
    keines der alten Richtungswoerter darin, Verschaerfung/Entwarnung tragen
    das Ampelwort, und der Sprung-Satz ist unveraendert."""
    from i18n import t

    werte = {"label": "X", "von": "1", "bis": "2"}
    farben = {"farbe_von": "A", "farbe_bis": "B"}
    verschaerfung = t("alarm.ampel.gestiegen", lang, **farben, **werte)
    entwarnung = t("alarm.ampel.entwarnung", lang, **farben, **werte)
    sprung = t("alarm.ampel.sprung", lang, farbe="C", **werte)
    for satz in (verschaerfung, entwarnung, sprung):
        for wort in (*_ALT["de"], *_ALT["en"]):
            assert wort not in satz, f"{lang}: {wort!r} in {satz!r}"
    soll = {
        "de": ("X von A auf B verschärft: 1 → 2",
               "Entwarnung X: von A auf B entspannt (1 → 2)",
               "X weiter C, großer Sprung: 1 → 2"),
        "en": ("X worsened from A to B: 1 → 2",
               "All clear X: eased from A to B (1 → 2)",
               "X still C, large jump: 1 → 2"),
    }[lang]
    assert (verschaerfung, entwarnung) == soll[:2], (verschaerfung, entwarnung)
    if lang == "de":
        assert sprung == soll[2], sprung


# ═══════ AC-9 — Orts-Vergleich traegt denselben Satz ══════════════════════════

def test_ac9_orts_vergleich_tagestief_verschaerft():
    """AC-9 GIVEN ein Orts-Vergleich, Temperatur „Alarm ab Orange" (Allgemein:
    Tagestief orange < -5 °C), Anker 5 °C / WHEN die Prognose −7 °C liefert /
    THEN traegt der Alarm „Tagestief von grün auf orange verschärft" wie der
    Trip, kein „gestiegen"."""
    from services.compare_alert import CompareAlertService
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    uid = _uid("cmp")
    preset_id = "cp-3631"
    try:
        clean_compare_user(uid)
        save_location(
            SavedLocation(id="loc-a", name="Vergleichsort", lat=LAT, lon=LON, elevation_m=1000),
            user_id=uid,
        )
        write_compare_briefings(compare_data_root() / uid, [{
            "id": preset_id, "name": "Vergleich 3631", "user_id": uid,
            "location_ids": ["loc-a"], "schedule": "daily", "weekday": 4,
            "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16,
            "empfaenger": ["dummy@example.com"], "created_at": "2026-08-01T00:00:00Z",
            "alert_cooldown_minutes": 0,
            "display_config": {"ampel": _ampel({"temperature": "orange"})},
        }])
        _profil(uid)
        CompareWeatherSnapshotService(user_id=uid).save(
            preset_id, "loc-a", _Quelle(temp_min_c=5.0).fetch("loc-a", LAT, LON),
        )
        mails: list = []
        CompareAlertService(
            settings=settings_email_only(), user_id=uid,
            weather_source=_Quelle(temp_min_c=-7.0),
            mail_sink=lambda subject, body, **_kw: mails.append((subject, body)),
        ).check_all_compare_presets()
        assert mails, "Orts-Vergleich: Tagestief gruen -> orange muss alarmieren."
        body = mails[-1][1]
        assert "Tagestief von grün auf orange verschärft" in body, body
        assert "gestiegen" not in body, body
    finally:
        clean_compare_user(uid)
