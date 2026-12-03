"""TDD RED -- Radar-Mail-Pruefer kennt das Soll fuer leere Ruhezeit und Ruhezeit 0 (#3720, AC-8).

SPEC: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md (Implementation Details 5, AC-8).

Bisher (#3628) brach ``soll_aus_konfig`` bei Ruhezeit 0/fehlend mit
„Soll nicht definiert (siehe #3720)“ ab (Exit 2). Neu:

- Ruhezeit fehlt oder ``null`` => Soll 120 Minuten („2 Stunden“ / „2 hours“).
- Ruhezeit ``0``             => Soll „kein Cooldown-Satz in der Mail“: eine Mail OHNE
  Satz besteht (auch die Struktur-Pruefung P-4 verlangt den Satz dann nicht), eine
  Mail MIT Satz faellt durch.

Kern-Schicht, kein Netz, kein Mock: die Mails entstehen echt aus dem kanonischen
Alarm-Renderer (Muster ``tests/tdd/test_radar_warn_mail_einstellungs_abgleich.py``),
der Pruefer wird als isoliertes Modul geladen (Muster
``tests/tdd/test_issue_830_radar_alert_validator.py``). Tests mit ``[Regressionsschutz]``
sind heute schon gruen.
"""
from __future__ import annotations

import email
import importlib.util
from email import policy
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / ".claude" / "hooks" / "radar_alert_mail_validator.py"
TRIP_NAME = "GATE3720 Probetrip Felsgrat"
ORTE = [
    {"id": "gate-3720-ort-1", "name": "Seehaus Nordufer", "lat": 47.0, "lon": 11.0,
     "elevation_m": 900},
    {"id": "gate-3720-ort-2", "name": "Almdorf Suedhang", "lat": 47.1, "lon": 11.2,
     "elevation_m": 1100},
]
_FEHLT = object()


def _pruefer():
    spec = importlib.util.spec_from_file_location("rmv3720", str(VALIDATOR_PATH))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _konfig(kontext: str, cooldown) -> dict:
    if kontext == "trip":
        konfig = {"id": "gate-3720-trip", "name": TRIP_NAME}
    else:
        konfig = {"id": "gate-3720-vergleich", "name": "GATE3720 Probevergleich",
                  "location_ids": [o["id"] for o in ORTE], "locations": ORTE}
    if cooldown is not _FEHLT:
        konfig["alert_cooldown_minutes"] = cooldown
    return konfig


def _dauer(minuten: int, lang: str) -> str:
    from i18n import tn

    if minuten % 60 == 0:
        return tn("alarm.dauer.stunden", minuten // 60, lang)
    return tn("alarm.dauer.minuten", minuten, lang)


# --------------------------------------------------------------------------- echte Mails
def _mime(subject: str, html: str, plain: str, lang: str) -> email.message.Message:
    from output.channels.email import build_mime_message

    msg = build_mime_message(
        subject=subject, body=html, from_addr="gregor_zwanzig@henemm.com",
        to_header="gregor-test@henemm.com", reply_to=None, html=True,
        plain_text_body=plain, mail_type="radar-alert", lang=lang,
    )
    return email.message_from_bytes(msg.as_bytes(), policy=policy.default)


def _trip_mail(lang: str, cooldown_display: str):
    from app.ampel import resolve_ampel
    from app.trip import Stage, Trip, Waypoint
    from output.renderers.alert.model import AlertMessage
    from output.renderers.alert.project import onset_event_from_fields
    from output.renderers.alert.render import render_email, render_subject

    trip = Trip(id="gate-3720-trip", name=TRIP_NAME, stages=[Stage(
        id="s1", name="Tag 1", date="2026-07-13", waypoints=[
            Waypoint(id="w1", name="Probe-Start", lat=46.62, lon=13.68, elevation_m=600)])])
    onset = onset_event_from_fields(SimpleNamespace(
        onset_minutes=25, onset_time="14:30", km_from=0.0, km_to=8.0, is_convective=False,
        intensity_label="Leichter Regen", source_label="Radar (DWD)", briefing_context=None,
        segment_id="Ziel",
    ))
    msg = AlertMessage(trip_short=trip.name, stand_at="13:05", events=(onset,),
                       source="Radar (DWD)", cooldown_display=cooldown_display,
                       ampel=resolve_ampel(trip))
    html, plain = render_email(msg, lang=lang)
    return _mime(render_subject(msg, lang=lang), html, plain, lang)


def _vergleich_mail(lang: str, cooldown_display: str):
    from app.user import SavedLocation
    from output.renderers.alert.render import render_email, render_subject
    from services.alert_channel_texts import build_onset_message
    from services.radar_service import NowcastResult

    konfig = _konfig("vergleich", _FEHLT)
    entities = [
        (o["name"], SavedLocation(id=o["id"], name=o["name"], lat=o["lat"], lon=o["lon"],
                                  elevation_m=o["elevation_m"]),
         NowcastResult(onset_minutes=10 + 5 * i, intensity_label="Leichter Regen",
                       source="Radar (DWD)"))
        for i, o in enumerate(ORTE)
    ]
    msg, _tz = build_onset_message(entities, preset=konfig, stand_at="13:05",
                                   cooldown_display=cooldown_display)
    html, plain = render_email(msg, lang=lang)
    return _mime(render_subject(msg, lang=lang), html, plain, lang)


_MAIL = {"trip": _trip_mail, "vergleich": _vergleich_mail}


# =========================================================================== leer => 120
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
@pytest.mark.parametrize("leer", [_FEHLT, None], ids=["fehlt", "null"])
def test_soll_leere_ruhezeit_ist_120_minuten(kontext, leer):
    """AC-8: leere Ruhezeit => Soll 120 Minuten statt „Soll nicht definiert“."""
    soll = _pruefer().soll_aus_konfig(_konfig(kontext, leer), kontext)
    assert soll["minuten"] == 120, soll


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_leere_ruhezeit_mail_mit_zwei_stunden_besteht(kontext, lang):
    """AC-8: leere Ruhezeit, Mail „hoechstens einmal in 2 Stunden“ => bestanden;
    Mail mit „30 Minuten“ => durchgefallen."""
    mod = _pruefer()
    soll = mod.soll_aus_konfig(_konfig(kontext, None), kontext)
    ok, fehler = mod.validate_message(_MAIL[kontext](lang, _dauer(120, lang)), soll=soll)
    assert ok, fehler
    ok_falsch, _ = mod.validate_message(_MAIL[kontext](lang, _dauer(30, lang)), soll=soll)
    assert not ok_falsch, "Mail mit 30 Minuten darf gegen Soll 120 nicht bestehen"


# =========================================================================== 0 => kein Satz
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_soll_ruhezeit_0_ist_definiert(kontext):
    """AC-8: Ruhezeit 0 => definiertes Soll („kein Cooldown-Satz“), kein SollFehler."""
    mod = _pruefer()
    try:
        mod.soll_aus_konfig(_konfig(kontext, 0), kontext)
    except mod.SollFehler as exc:
        pytest.fail(f"Ruhezeit 0 muss ein definiertes Soll haben, erhalten: {exc}")


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_ruhezeit_0_mail_ohne_satz_besteht(kontext, lang):
    """AC-8: Ruhezeit 0, echte Mail OHNE Cooldown-Satz => bestanden (auch P-4)."""
    mod = _pruefer()
    soll = mod.soll_aus_konfig(_konfig(kontext, 0), kontext)
    ok, fehler = mod.validate_message(_MAIL[kontext](lang, ""), soll=soll)
    assert ok, fehler


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_ruhezeit_0_mail_mit_satz_faellt_durch(kontext, lang):
    """AC-8: Ruhezeit 0, Mail nennt doch eine Dauer („2 Stunden“ oder „0 Stunden“)
    => durchgefallen."""
    mod = _pruefer()
    soll = mod.soll_aus_konfig(_konfig(kontext, 0), kontext)
    for dauer in (_dauer(120, lang), _dauer(0, lang)):
        ok, _ = mod.validate_message(_MAIL[kontext](lang, dauer), soll=soll)
        assert not ok, f"Ruhezeit 0: Mail mit „{dauer}“ darf nicht bestehen"


# =========================================================================== Bestand
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_soll_gesetzte_ruhezeit_bleibt(kontext):
    """[Regressionsschutz] gesetzte Ruhezeit 90 => Soll 90 Minuten."""
    assert _pruefer().soll_aus_konfig(_konfig(kontext, 90), kontext)["minuten"] == 90


def test_ohne_soll_verlangt_p4_weiter_den_satz():
    """[Regressionsschutz] Ohne ``--konfig`` (kein Soll) bleibt P-4: Mail ohne
    Cooldown-Satz faellt durch."""
    ok, fehler = _pruefer().validate_message(_trip_mail("de", ""))
    assert not ok and any(f.startswith("P-4") for f in fehler), fehler
