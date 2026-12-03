"""TDD RED -- Radar- und Warn-Mail gegen die Einstellung prüfen (#3628, Epic #3585, Scheibe S4).

Spec: docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md (AC-1..AC-8, AC-10, AC-11;
AC-9 in tests/tdd/test_alarm_gate_abweichungs_nachweis.py, AC-12 in
tests/tdd/test_issue_830_radar_alert_validator.py). Dateiname nach Verhalten statt nach
Issue-Nummer (Testnamen-Gate, #1196); die Spec nennt ``test_issue_3628_radar_warn_mail_soll.py``.

Kern-Schicht, kein Netz, kein Mock-Theater:
- Die Mails entstehen ECHT aus der Fixture-Einstellung ``tests/fixtures/alarm_soll/*.json``:
  Radar-Trip über ``radar_alert_service._cooldown_display`` + Alarm-Renderer, Radar-Vergleich
  über ``compare_radar_alert._format_cooldown_display`` + ``alert_channel_texts.build_onset_message``,
  Warn-Mails über ``NotificationService.send_official_alert`` bzw.
  ``send_multi_location_official_alert`` bis zum Draht (``EmailOutput`` echt, nur
  ``smtplib.SMTP`` ist die aufzeichnende Gegenstelle ``draht``).
- Die Prüfer laufen als Unterprozess mit ``--eml`` (``validator_lauf``: Hook-Kopie in einem
  eigenen Git-Repo, Log in ``tmp_path``, nie im echten Repo).
- Verfälschungen per String-Ersetzung am echten Render-Output (alle Text-Teile bzw. Betreff).

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese)
--------------------------------------------------------------------
Prüfer ``radar_alert_mail_validator.py`` und ``official_alert_mail_validator.py``:
    ``--konfig <json>`` und ``--kontext trip|vergleich`` (optional). Mit ``--konfig``: Exit 0 nur
    bei Struktur UND Soll, Exit 1 mit Soll und Ist, Exit 2 bei unlesbarer Konfig, fehlendem
    ``--kontext`` oder nicht definierbarem Soll (Radar: Ruhezeit 0/fehlend, Meldung
    „Soll nicht definiert (siehe #3720)"). Log-Feld ``einstellung_geprueft: true|false``.
    Ohne ``--konfig``: stderr nennt „Einstellungs-Abgleich nicht geprüft".
``scripts/send_gate_test_mails.py``:
    Modul-Konstante ``ALARM_SOLL_FIXTURES = {"trip": <pfad>, "vergleich": <pfad>}`` (Pfad absolut
    oder relativ zur Repo-Wurzel; einzige Soll-Quelle der Fälle radar, radar-compare, official,
    official-compare -- der Test biegt sie auf eine Kopie um). ``--only official-compare`` neu.
    Je gesendeter Mail EINE Ausgabezeile mit dem fertigen Prüfaufruf (shlex-zerlegbar, enthält
    den Prüfer-Dateinamen), danach ``--konfig <fixture>``, ``--kontext trip|vergleich``,
    ``--subject-contains <Fragment des Betreffs>``, ``--lang de|en``.
"""
# ruff: noqa: F811
from __future__ import annotations

import ast
import email
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import date, datetime, timezone
from email import policy
from email.header import Header, decode_header, make_header
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tests.helpers.mail_lang_fixture import bearbeite, validator_lauf
from tests.tdd.test_gate_testmails_zweisprachig import _skript, draht  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
RADAR = "radar_alert_mail_validator"
OFFICIAL = "official_alert_mail_validator"
LOG_ART = {RADAR: "radar_alert_validation", OFFICIAL: "official_alert_validation"}
FIX_DIR = ROOT / "tests" / "fixtures" / "alarm_soll"
FIX = {"trip": FIX_DIR / "trip.json", "vergleich": FIX_DIR / "vergleich.json"}
UTC = timezone.utc

PRAEFIX = {"de": "höchstens einmal in", "en": "at most once in"}
HERKUNFT = {"de": "Amtliche Warnung", "en": "Official warning"}
ORTE_WORT = {"de": "Orte", "en": "Locations"}
FREMDER_TRIP = "GATE3628 Fremdtrip Kamm"
FREMDER_ORT = "Fremdort Weststeig"
FREMDER_VERGLEICH = "GATE3628 Fremdvergleich Moor"
HINWEIS_OHNE = "Einstellungs-Abgleich nicht geprüft"
SOLL_UNDEFINIERT = "Soll nicht definiert"


# --------------------------------------------------------------------------- Fixture-Einstellung
def _konfig(kontext: str) -> dict:
    return json.loads(FIX[kontext].read_text(encoding="utf-8"))


def _konfig_kopie(tmp_path: Path, kontext: str, **aenderung) -> Path:
    """Fixture-KOPIE mit geänderten Feldern (Merge; ``None`` = Feld entfernen)."""
    daten = _konfig(kontext)
    for k, v in aenderung.items():
        if v is None:
            daten.pop(k, None)
        else:
            daten[k] = v
    marke = "_".join(f"{k}-{v}" for k, v in sorted(aenderung.items()))
    ziel = tmp_path / f"konfig_{kontext}_{marke}.json"
    ziel.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return ziel


def _trip(konfig: dict):
    from app.trip import Stage, Trip, Waypoint

    stage = Stage(id="s1", name="Tag 1", date=date(2026, 7, 13), waypoints=[
        Waypoint(id="w1", name="Probe-Start", lat=46.62, lon=13.68, elevation_m=600)])
    return Trip(id=konfig.get("id", "gate-3628-trip"), name=konfig["name"], stages=[stage],
                alert_cooldown_minutes=konfig.get("alert_cooldown_minutes"))


def _orte(konfig: dict) -> list:
    from app.user import SavedLocation

    return [SavedLocation(id=o["id"], name=o["name"], lat=o.get("lat", 47.0),
                          lon=o.get("lon", 11.0), elevation_m=o.get("elevation_m", 900))
            for o in konfig["locations"]]


# --------------------------------------------------------------------------- Echte Mails
def _mime(subject: str, html: str, plain: str, mail_type: str, lang: str) -> bytes:
    from output.channels.email import build_mime_message

    msg = build_mime_message(
        subject=subject, body=html, from_addr="gregor_zwanzig@henemm.com",
        to_header="gregor-test@henemm.com", reply_to=None, html=True,
        plain_text_body=plain, mail_type=mail_type, lang=lang,
    )
    return msg.as_bytes()


def radar_trip_mail(lang: str, konfig: dict | None = None) -> bytes:
    """Trip-Radar-Alarm aus der Einstellung: Ruhezeit über ``_cooldown_display(trip)``."""
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage
    from output.renderers.alert.project import onset_event_from_fields
    from output.renderers.alert.render import render_email, render_subject
    from services.radar_alert_service import _cooldown_display

    trip = _trip(konfig or _konfig("trip"))
    onset = onset_event_from_fields(SimpleNamespace(
        onset_minutes=25, onset_time="14:30", km_from=0.0, km_to=8.0, is_convective=False,
        intensity_label="Leichter Regen", source_label="Radar (DWD)", briefing_context=None,
        segment_id="Ziel",
    ))
    msg = AlertMessage(trip_short=trip.name, stand_at="13:05", events=(onset,),
                       source="Radar (DWD)", cooldown_display=_cooldown_display(trip, lang=lang),
                       ampel=resolve_ampel(trip))
    html, plain = render_email(msg, lang=lang)
    return _mime(render_subject(msg, lang=lang), html, plain, "radar-alert", lang)


def radar_vergleich_mail(lang: str, anzahl: int = 2, konfig: dict | None = None) -> bytes:
    """Vergleichs-Radar-Alarm aus der Einstellung (Orte + Ruhezeit des Presets)."""
    from output.renderers.alert.render import render_email, render_subject
    from services.alert_channel_texts import build_onset_message
    from services.compare_radar_alert import _format_cooldown_display
    from services.radar_service import NowcastResult

    konfig = konfig or _konfig("vergleich")
    entities = [(o.name, o, NowcastResult(onset_minutes=10 + 5 * i, intensity_label="Leichter Regen",
                                          source="Radar (DWD)"))
                for i, o in enumerate(_orte(konfig)[:anzahl])]
    msg, _tz = build_onset_message(
        entities, preset=konfig, stand_at="13:05",
        cooldown_display=_format_cooldown_display(konfig["alert_cooldown_minutes"], lang=lang),
    )
    html, plain = render_email(msg, lang=lang)
    return _mime(render_subject(msg, lang=lang), html, plain, "radar-alert", lang)


def _gewitter():
    from services.official_alerts.models import OfficialAlert

    return OfficialAlert(source="geosphere_warn", hazard="thunderstorm", level=3, label="Gewitter",
                         valid_from=datetime(2026, 7, 13, 15, 0, tzinfo=UTC),
                         valid_to=datetime(2026, 7, 13, 21, 0, tzinfo=UTC),
                         region_label="Hermagor-Pressegger See")


def _settings():
    from app.config import Settings

    settings = Settings().for_testing()
    assert settings.can_send_email(), "Vorbedingung: Mail-Testpfad (draht) aktiv"
    return settings.model_copy(update={"mail_to": "gregor-test@henemm.com"})


def _letzte(draht, vorher: int) -> bytes:
    neu = draht[vorher:]
    assert len(neu) == 1, f"genau eine Mail erwartet, eingeliefert: {len(neu)}"
    return neu[0][1].encode()


def warn_trip_mail(draht, lang: str) -> bytes:
    """Amtliche Warnung eines Trips über ``NotificationService.send_official_alert``."""
    from services.notification_service import NotificationService

    vorher = len(draht)
    ergebnis = NotificationService(_settings(), "gate-3628-probe", lang=lang).send_official_alert(
        trip=_trip(_konfig("trip")), notices=[(_gewitter(), ["1"])], effective_channels={"email"})
    assert ergebnis.sent, "Warn-Mail Trip nicht versendet"
    return _letzte(draht, vorher)


def warn_vergleich_mail(draht, lang: str) -> bytes:
    """Amtliche Warnung eines Vergleichs über ``send_multi_location_official_alert``."""
    from services.notification_service import NotificationService

    konfig = _konfig("vergleich")
    orte = _orte(konfig)
    vorher = len(draht)
    ergebnis = NotificationService(_settings(), "gate-3628-probe", lang=lang) \
        .send_multi_location_official_alert(konfig["name"], orte, [(_gewitter(), [orte[0].id])],
                                            {"email"})
    assert ergebnis.sent, "Warn-Mail Vergleich nicht versendet"
    return _letzte(draht, vorher)


# --------------------------------------------------------------------------- Verfälschung
def _textteile(eml: bytes) -> list[str]:
    msg = email.message_from_bytes(eml)
    return [p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8")
            for p in msg.walk() if p.get_content_maintype() == "text"]


def _betreff(eml: bytes) -> str:
    return str(make_header(decode_header(email.message_from_bytes(eml)["Subject"])))


def _ersetze_text(eml: bytes, alt: str, neu: str) -> bytes:
    """``alt`` -> ``neu`` in JEDEM Text-Teil (Klartext und HTML); Vorbedingung: ``alt`` steht
    in jedem Teil, sonst prüfte die Verfälschung nur einen Teil."""
    teile = _textteile(eml)
    assert teile and all(alt in t for t in teile), f"Vorbedingung: {alt!r} fehlt in einem Text-Teil"
    return bearbeite(eml, lambda t: t.replace(alt, neu))


def _ersetze_betreff(eml: bytes, alt: str, neu: str) -> bytes:
    betreff = _betreff(eml)
    assert alt in betreff, f"Vorbedingung: {alt!r} fehlt im Betreff {betreff!r}"
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    msg.replace_header("Subject", str(Header(betreff.replace(alt, neu), "utf-8")))
    return msg.as_bytes()


# --------------------------------------------------------------------------- Prüfer-Lauf
def _pruefe(tmp_path: Path, pruefer: str, eml: bytes, *args: str):
    """Prüfer als Unterprozess; Rückgabe (Prozess, Ausgabe, Log dieses Laufs oder None)."""
    log_dir = tmp_path / "repo" / ".claude" / "workflows" / "_log"
    vorher = set(log_dir.glob("*.yaml")) if log_dir.exists() else set()
    lauf, log_dir = validator_lauf(tmp_path, pruefer, eml, *args)
    neu = sorted(set(log_dir.glob(f"*_{LOG_ART[pruefer]}.yaml")) - vorher) if log_dir.exists() else []
    log = yaml.safe_load(neu[-1].read_text(encoding="utf-8")) if neu else None
    return lauf, lauf.stdout + lauf.stderr, log


def _mit_konfig(kontext: str, konfig: Path | None = None) -> list[str]:
    return ["--konfig", str(konfig or FIX[kontext]), "--kontext", kontext]


def _kein_argparse_fehler(out: str) -> None:
    assert "unrecognized arguments" not in out, f"Prüfer kennt --konfig/--kontext nicht:\n{out}"


def _besteht(lauf, out, log) -> None:
    _kein_argparse_fehler(out)
    assert lauf.returncode == 0, out
    assert log is not None, "Prüfer schrieb kein Log"
    assert log.get("einstellung_geprueft") is True, f"Log ohne einstellung_geprueft: true: {log}"


def _scheitert(lauf, out, *genannt) -> None:
    """``genannt`` darf mit dem Log aus ``_pruefe`` beginnen (Aufruf ``*_pruefe(...)``);
    dann muss das Log ``passed: false`` tragen. Danach folgen die genannten Texte."""
    if genannt and not isinstance(genannt[0], str):
        log, genannt = genannt[0], genannt[1:]
        assert log is not None and log.get("passed") is False, f"Log ohne passed: false: {log}"
    _kein_argparse_fehler(out)
    assert lauf.returncode == 1, f"Exit 1 erwartet, bekam {lauf.returncode}:\n{out}"
    for teil in genannt:
        assert teil in out, f"Meldung nennt {teil!r} nicht:\n{out}"


def _dauer(lang: str, minuten: int) -> str:
    """Soll-Wortlaut, hier im Test von Hand (Katalog alarm.dauer.*)."""
    if minuten % 60 == 0:
        n = minuten // 60
        return {"de": f"{n} Stunde" if n == 1 else f"{n} Stunden",
                "en": f"{n} hour" if n == 1 else f"{n} hours"}[lang]
    return {"de": f"{minuten} Minuten", "en": f"{minuten} minutes"}[lang]


# =========================================================================== Fixtures
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_fixture_existiert_als_soll_quelle(kontext):
    daten = _konfig(kontext)
    assert daten["name"]
    if kontext == "trip":
        assert daten["alert_cooldown_minutes"] == 90
    else:
        assert daten["alert_cooldown_minutes"] == 120
        assert daten["location_ids"] == [o["id"] for o in daten["locations"]]
        assert all(o["name"] for o in daten["locations"])


# =========================================================================== AC-1
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_radar_trip_mail_aus_fixture_besteht_mit_einstellung(tmp_path, lang):
    eml = radar_trip_mail(lang)
    assert any(f"{PRAEFIX[lang]} {_dauer(lang, 90)}" in t for t in _textteile(eml)), \
        "Vorbedingung: Mail trägt die Ruhezeit der Fixture (90 Minuten)"
    _besteht(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("trip")))


# =========================================================================== AC-2
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", ["zahl", "einheit", "stelle"])
def test_ac2_verfaelschte_dauer_exit_1(tmp_path, lang, fall):
    soll = _dauer(lang, 90)
    falsch = {
        "zahl": _dauer(lang, 45),
        "einheit": {"de": "90 Stunden", "en": "90 hours"}[lang],
        "stelle": {"de": f"kurzer Zeit ({soll})", "en": f"a short time ({soll})"}[lang],
    }[fall]
    eml = _ersetze_text(radar_trip_mail(lang), f"{PRAEFIX[lang]} {soll}", f"{PRAEFIX[lang]} {falsch}")
    genannt = (soll,) if fall == "stelle" else (soll, falsch)
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("trip")), *genannt)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_volle_stunde_60_minuten_gibt_eine_stunde(tmp_path, lang):
    """60 Minuten: Soll „1 Stunde" / „1 hour" (Singular), echte Mail aus derselben Einstellung."""
    konfig = _konfig_kopie(tmp_path, "trip", alert_cooldown_minutes=60)
    eml = radar_trip_mail(lang, json.loads(konfig.read_text(encoding="utf-8")))
    assert any(f"{PRAEFIX[lang]} {_dauer(lang, 60)}" in t for t in _textteile(eml)), "Vorbedingung"
    _besteht(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("trip", konfig)))
    # Gegenprobe: die 90-Minuten-Mail passt nicht zur 60-Minuten-Einstellung.
    _scheitert(*_pruefe(tmp_path, RADAR, radar_trip_mail(lang), *_mit_konfig("trip", konfig)),
               _dauer(lang, 60))


# =========================================================================== AC-3
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_fremder_trip_name_in_der_betreff_klammer_exit_1(tmp_path, lang):
    name = _konfig("trip")["name"]
    eml = _ersetze_betreff(radar_trip_mail(lang), f"[{name}]", f"[{FREMDER_TRIP}]")
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("trip")), name, FREMDER_TRIP)


# =========================================================================== AC-4
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("anzahl", [1, 2])
def test_ac4_vergleichs_radar_mail_aus_fixture_besteht(tmp_path, lang, anzahl):
    eml = radar_vergleich_mail(lang, anzahl)
    assert any(f"{PRAEFIX[lang]} {_dauer(lang, 120)}" in t for t in _textteile(eml)), \
        "Vorbedingung: volle Stunde (120 Minuten) gibt den Stundenzweig"
    _besteht(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("vergleich")))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_fremder_ort_in_der_betreff_klammer_exit_1(tmp_path, lang):
    ort = _konfig("vergleich")["locations"][1]["name"]
    eml = _ersetze_text(radar_vergleich_mail(lang), ort, FREMDER_ORT)
    eml = _ersetze_betreff(eml, ort, FREMDER_ORT)
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("vergleich")), FREMDER_ORT)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_ort_der_klammer_fehlt_im_body_exit_1(tmp_path, lang):
    ort = _konfig("vergleich")["locations"][1]["name"]
    eml = _ersetze_text(radar_vergleich_mail(lang), ort, "")
    assert ort in _betreff(eml), "Vorbedingung: Ort bleibt in der Betreff-Klammer"
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("vergleich")), ort)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_vergleich_mit_trip_dauer_exit_1(tmp_path, lang):
    """Vergleichs-Soll ist 120 -> „2 Stunden"; eine Mail mit 90 Minuten fällt durch."""
    soll = _dauer(lang, 120)
    eml = _ersetze_text(radar_vergleich_mail(lang), f"{PRAEFIX[lang]} {soll}",
                        f"{PRAEFIX[lang]} {_dauer(lang, 90)}")
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("vergleich")), soll)


# =========================================================================== AC-5
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_warn_mail_trip_aus_fixture_besteht(draht, tmp_path, lang):
    eml = warn_trip_mail(draht, lang)
    name = _konfig("trip")["name"]
    assert _betreff(eml).startswith(f"[{name}]"), _betreff(eml)
    assert all(f"{name} · {HERKUNFT[lang]}" in t for t in _textteile(eml)), "Vorbedingung Fußzeile"
    _besteht(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("trip")))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_falscher_trip_name_im_betreff_exit_1(draht, tmp_path, lang):
    name = _konfig("trip")["name"]
    eml = _ersetze_betreff(warn_trip_mail(draht, lang), f"[{name}]", f"[{FREMDER_TRIP}]")
    lauf, out, _log = _pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("trip"))
    _scheitert(lauf, out, name, FREMDER_TRIP)
    assert "Betreff" in out, f"Meldung nennt die Stelle (Betreff) nicht:\n{out}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_falscher_trip_name_in_der_fusszeile_exit_1(draht, tmp_path, lang):
    name = _konfig("trip")["name"]
    eml = _ersetze_text(warn_trip_mail(draht, lang), f"{name} · {HERKUNFT[lang]}",
                        f"{FREMDER_TRIP} · {HERKUNFT[lang]}")
    lauf, out, _log = _pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("trip"))
    _scheitert(lauf, out, name, FREMDER_TRIP)
    assert re.search(r"Fu(ß|ss)zeile", out), f"Meldung nennt die Stelle (Fußzeile) nicht:\n{out}"


# =========================================================================== AC-6
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_warn_mail_vergleich_aus_fixture_besteht(draht, tmp_path, lang):
    eml = warn_vergleich_mail(draht, lang)
    konfig = _konfig("vergleich")
    assert _betreff(eml).startswith(f"[{konfig['name']}]"), _betreff(eml)
    assert all(f"{ORTE_WORT[lang]} · {HERKUNFT[lang]}" in t for t in _textteile(eml)), "Vorbedingung"
    _besteht(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_vergleichsname_in_der_fusszeile_statt_orte_exit_1(draht, tmp_path, lang):
    name = _konfig("vergleich")["name"]
    eml = _ersetze_text(warn_vergleich_mail(draht, lang), f"{ORTE_WORT[lang]} · {HERKUNFT[lang]}",
                        f"{name} · {HERKUNFT[lang]}")
    _scheitert(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")),
               f"{ORTE_WORT[lang]} · {HERKUNFT[lang]}")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_fremder_ort_im_body_exit_1(draht, tmp_path, lang):
    ort = _konfig("vergleich")["locations"][0]["name"]
    eml = _ersetze_text(warn_vergleich_mail(draht, lang), ort, FREMDER_ORT)
    eml = _ersetze_betreff(eml, ort, FREMDER_ORT)
    _scheitert(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")), FREMDER_ORT)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_falscher_vergleichsname_im_betreff_exit_1(draht, tmp_path, lang):
    name = _konfig("vergleich")["name"]
    eml = _ersetze_betreff(warn_vergleich_mail(draht, lang), f"[{name}]", f"[{FREMDER_VERGLEICH}]")
    _scheitert(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")),
               name, FREMDER_VERGLEICH)


# =========================================================================== AC-7
@pytest.mark.parametrize("ruhezeit", [0, None], ids=["null", "fehlt"])
def test_ac7_ruhezeit_null_oder_fehlend_hat_definiertes_soll(tmp_path, ruhezeit):
    """#3720 (AC-8): fehlend => Soll 120 Minuten („2 Stunden“), 0 => Soll „kein
    Cooldown-Satz“. Die echt gerenderte Mail derselben Einstellung besteht (Exit 0),
    die Fixture-Mail mit „90 Minuten“ fällt gegen dieses Soll durch (Exit 1)."""
    konfig = _konfig_kopie(tmp_path, "trip", alert_cooldown_minutes=ruhezeit)
    daten = json.loads(konfig.read_text(encoding="utf-8"))
    _besteht(*_pruefe(tmp_path, RADAR, radar_trip_mail("de", daten), *_mit_konfig("trip", konfig)))
    lauf, out, _log = _pruefe(tmp_path, RADAR, radar_trip_mail("de"), *_mit_konfig("trip", konfig))
    _kein_argparse_fehler(out)
    assert lauf.returncode == 1, f"90-Minuten-Mail gegen Soll {ruhezeit!r}: Exit 1, bekam {lauf.returncode}:\n{out}"
    assert SOLL_UNDEFINIERT not in out, out


@pytest.mark.parametrize("pruefer,mail", [(RADAR, "radar"), (OFFICIAL, "warn")])
def test_ac7_unlesbare_konfig_exit_2(draht, tmp_path, pruefer, mail):
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("{kein json", encoding="utf-8")
    eml = radar_trip_mail("de") if mail == "radar" else warn_trip_mail(draht, "de")
    lauf, out, _log = _pruefe(tmp_path, pruefer, eml, *_mit_konfig("trip", kaputt))
    _kein_argparse_fehler(out)
    assert lauf.returncode == 2, out


@pytest.mark.parametrize("pruefer,mail", [(RADAR, "radar"), (OFFICIAL, "warn")])
def test_ac7_konfig_ohne_kontext_exit_2(draht, tmp_path, pruefer, mail):
    eml = radar_trip_mail("de") if mail == "radar" else warn_trip_mail(draht, "de")
    lauf, out, _log = _pruefe(tmp_path, pruefer, eml, "--konfig", str(FIX["trip"]))
    _kein_argparse_fehler(out)
    assert lauf.returncode == 2, out


# =========================================================================== AC-8
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("pruefer", [RADAR, OFFICIAL])
def test_ac8_ohne_konfig_struktur_unveraendert_und_log_false(draht, tmp_path, lang, pruefer):
    eml = radar_trip_mail(lang) if pruefer == RADAR else warn_trip_mail(draht, lang)
    lauf, out, log = _pruefe(tmp_path, pruefer, eml)
    assert lauf.returncode == 0, out
    assert HINWEIS_OHNE in lauf.stderr, f"stderr ohne Hinweis {HINWEIS_OHNE!r}:\n{lauf.stderr}"
    assert log is not None and log.get("einstellung_geprueft") is False, log


@pytest.mark.parametrize("pruefer", [RADAR, OFFICIAL])
def test_ac8_ohne_konfig_fehlerhafte_mail_bleibt_exit_1(draht, tmp_path, pruefer):
    """Strukturprüfung unverändert: dieselbe echte Mail ohne Pflichtteil fällt durch."""
    if pruefer == RADAR:
        eml = _ersetze_text(radar_trip_mail("de"), PRAEFIX["de"], "irgendwann")  # P-4
    else:
        eml = _ersetze_text(warn_trip_mail(draht, "de"), "abgerufen bei", "irgendwo")  # P-4
    lauf, out, log = _pruefe(tmp_path, pruefer, eml)
    assert lauf.returncode == 1, out
    assert log is not None and log.get("passed") is False, log


# =========================================================================== AC-10
PRUEFER_JE_FALL = {"radar": (RADAR, "trip"), "radar-compare": (RADAR, "vergleich"),
                   "official": (OFFICIAL, "trip"), "official-compare": (OFFICIAL, "vergleich")}


def _absolut(pfad: str) -> Path:
    p = Path(pfad)
    return (p if p.is_absolute() else ROOT / p).resolve()


def _wert(argv: list[str], flag: str) -> str:
    assert flag in argv, f"{flag} fehlt im Prüfaufruf: {argv}"
    return argv[argv.index(flag) + 1]


def _pruefaufrufe(out: str, pruefer: str) -> list[list[str]]:
    aufrufe = []
    for zeile in out.splitlines():
        if f"{pruefer}.py" not in zeile:
            continue
        teile = shlex.split(zeile)
        i = next(i for i, t in enumerate(teile) if t.endswith(f"{pruefer}.py"))
        aufrufe.append(teile[i + 1:])
    return aufrufe


def _skriptlauf(mod, draht, capsys, fall: str, lang: str):
    vorher = len(draht)
    kw = {"herkunft": lambda _root: "staging"} if lang == "en" else {}
    try:
        code = mod.main(["--only", fall, "--lang", lang], **kw)
    except SystemExit as exc:
        pytest.fail(f"send_gate_test_mails.py kennt --only {fall} nicht (argparse Exit {exc.code})")
    out = capsys.readouterr().out
    assert code == 0, out
    return [roh.encode() for _an, roh in draht[vorher:]], out


def _pruefe_skriptmails(tmp_path, mails, out, fall, lang, soll_konfig: Path):
    pruefer, kontext = PRUEFER_JE_FALL[fall]
    aufrufe = _pruefaufrufe(out, pruefer)
    assert mails, out
    assert len(aufrufe) == len(mails), f"je Mail ein Prüfaufruf erwartet ({len(mails)}):\n{out}"
    for eml, argv in zip(mails, aufrufe):
        assert _wert(argv, "--kontext") == kontext, argv
        konfig = _absolut(_wert(argv, "--konfig"))
        assert konfig == soll_konfig.resolve(), f"--konfig muss die Fixture sein: {argv}"
        assert _wert(argv, "--subject-contains") in _betreff(eml), (argv, _betreff(eml))
        assert _wert(argv, "--lang") == lang, argv
        neu = list(argv)
        neu[neu.index("--konfig") + 1] = str(konfig)
        lauf, aus, log = _pruefe(tmp_path, pruefer, eml, *neu)
        _besteht(lauf, aus, log)


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", list(PRUEFER_JE_FALL))
def test_ac10_skript_baut_fall_aus_fixture_und_prueft_mit_einstellung(draht, capsys, tmp_path,
                                                                     fall, lang):
    mod = _skript()
    mails, out = _skriptlauf(mod, draht, capsys, fall, lang)
    _pruefe_skriptmails(tmp_path, mails, out, fall, lang, FIX[PRUEFER_JE_FALL[fall][1]])


@pytest.mark.parametrize("fall,kontext,minuten", [("radar", "trip", 60),
                                                  ("radar-compare", "vergleich", 45)])
def test_ac10_ruhezeit_der_testmail_folgt_der_fixture(draht, capsys, tmp_path, monkeypatch,
                                                      fall, kontext, minuten):
    mod = _skript()
    if not hasattr(mod, "ALARM_SOLL_FIXTURES"):
        pytest.fail("send_gate_test_mails.py hat keine Soll-Quelle ALARM_SOLL_FIXTURES")
    # Bestand der Fixture: Trip 90 -> „90 Minuten", Vergleich 120 -> „2 Stunden".
    mails, _out = _skriptlauf(mod, draht, capsys, fall, "de")
    bestand = _dauer("de", _konfig(kontext)["alert_cooldown_minutes"])
    assert mails and all(any(f"{PRAEFIX['de']} {bestand}" in t for t in _textteile(m)) for m in mails)
    # Geänderte Fixture-KOPIE als Soll-Quelle: Mail und Prüfaufruf folgen ihr.
    kopie = _konfig_kopie(tmp_path, kontext, alert_cooldown_minutes=minuten)
    monkeypatch.setitem(mod.ALARM_SOLL_FIXTURES, kontext, str(kopie))
    mails, out = _skriptlauf(mod, draht, capsys, fall, "de")
    neu = _dauer("de", minuten)
    for m in mails:
        assert any(f"{PRAEFIX['de']} {neu}" in t for t in _textteile(m)), \
            f"Ruhezeit folgt der Fixture nicht ({neu!r} erwartet)"
    _pruefe_skriptmails(tmp_path, mails, out, fall, "de", kopie)


# =========================================================================== AC-11
_PRODUKT_VERFAELSCHT = """
import runpy, sys
sys.path.insert(0, {src!r})
import services.radar_alert_service as ras
import services.compare_radar_alert as cra
import output.renderers.email.helpers as eh
from i18n import catalog as _cat
def _verboten(*a, **k):
    raise RuntimeError("Produkt-Soll benutzt (T6)")
ras.cooldown_text = ras._cooldown_display = cra._format_cooldown_display = _verboten
eh.build_origin_footer = _verboten
texte = _cat.get_catalog().texte
for lang in ("de", "en"):
    for k in list(texte[lang]):
        if k.startswith("alarm.dauer."):
            texte[lang][k] = "{{count}} Wochen"
    texte[lang]["mail.herkunft.amtliche_warnung"] = "Verfaelschte Herkunft"
    texte[lang]["versand.kontext.ortsvergleich"] = "Verfaelschte Orte"
sys.argv = [{skript!r}, *{argv!r}]
runpy.run_path({skript!r}, run_name="__main__")
"""


def _ohne_zeit(text: str) -> str:
    return re.sub(r"\d{4}-\d\d-\d\d[T ][\d:.]+", "<zeit>", text)


def _ac11_mail(draht, art: str) -> tuple[str, str, bytes, int]:
    """(Prüfer, Kontext, Mail, erwarteter Exit)."""
    if art == "radar_gut":
        return RADAR, "trip", radar_trip_mail("de"), 0
    if art == "radar_en_gut":
        return RADAR, "trip", radar_trip_mail("en"), 0
    if art == "radar_dauer_falsch":
        return RADAR, "trip", _ersetze_text(radar_trip_mail("de"), f"{PRAEFIX['de']} 90 Minuten",
                                            f"{PRAEFIX['de']} 2 Stunden"), 1
    if art == "warn_vergleich_gut":
        return OFFICIAL, "vergleich", warn_vergleich_mail(draht, "de"), 0
    name = _konfig("vergleich")["name"]
    return OFFICIAL, "vergleich", _ersetze_text(
        warn_vergleich_mail(draht, "de"), "Orte · Amtliche Warnung", f"{name} · Amtliche Warnung"), 1


@pytest.mark.parametrize("art", ["radar_gut", "radar_en_gut", "radar_dauer_falsch",
                                 "warn_vergleich_gut", "warn_fusszeile_falsch"])
def test_ac11_verfaelschtes_produkt_soll_aendert_das_urteil_nicht(draht, tmp_path, art):
    pruefer, kontext, eml, erwartet = _ac11_mail(draht, art)
    argv_soll = _mit_konfig(kontext)
    lauf, out, _log = _pruefe(tmp_path, pruefer, eml, *argv_soll)
    _kein_argparse_fehler(out)
    assert lauf.returncode == erwartet, out
    kopie = tmp_path / "repo"
    skript = str(kopie / ".claude" / "hooks" / f"{pruefer}.py")
    argv = ["--eml", str(tmp_path / f"{pruefer}.eml"), *argv_soll]
    code = _PRODUKT_VERFAELSCHT.format(src=str(ROOT / "src"), skript=skript, argv=argv)
    falsch = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            cwd=str(kopie), timeout=180,
                            env={**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "test-2663-sprache"})
    assert falsch.returncode == lauf.returncode, falsch.stdout + falsch.stderr
    assert _ohne_zeit(falsch.stdout + falsch.stderr) == _ohne_zeit(out)


_PRODUKT_PAKETE = {"services", "output", "app", "api", "providers", "formatters", "web"}
_ERLAUBT = {"app.config"}  # IMAP-Zugang (_open_test_imap), kein Soll


def _produkt_importe(pfad: Path) -> list[str]:
    funde = []
    for knoten in ast.walk(ast.parse(pfad.read_text(encoding="utf-8"))):
        namen = []
        if isinstance(knoten, ast.Import):
            namen = [a.name for a in knoten.names]
        elif isinstance(knoten, ast.ImportFrom) and knoten.module and not knoten.level:
            namen = [knoten.module]
        funde += [n for n in namen if n.split(".")[0] in _PRODUKT_PAKETE and n not in _ERLAUBT]
    return funde


@pytest.mark.parametrize("pruefer", [RADAR, OFFICIAL])
def test_ac11_pruefer_importiert_kein_produkt_soll(pruefer):
    """T6: Soll nur aus der Handtabelle im Prüfer (Katalog-Strukturwörter über ``_mail_lang``
    bleiben Strukturprüfung; Dauer-, Herkunfts- und Orte-Wortlaut bewacht der Lauf oben)."""
    from tests.helpers.katalog_verarbeitung_scan import scanne_validatoren

    datei = HOOKS / f"{pruefer}.py"
    assert _produkt_importe(datei) == []
    assert scanne_validatoren([datei]) == []


# =========================================================================== Adversary-Luecken
# Fix-Loop 1 (#3628, Adversary F001-F004, F006): gezielte Verfaelschungen am echten Render-Output.
def _ersetze_in_teil(eml: bytes, typ: str, alt: str, neu: str) -> bytes:
    """``alt`` -> ``neu`` NUR im Text-Teil ``typ`` (text/plain bzw. text/html)."""
    from tests.helpers.mail_lang_fixture import _setze_text

    msg = email.message_from_bytes(eml, policy=policy.compat32)
    treffer = 0
    for part in msg.walk():
        if part.get_content_type() == typ:
            text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
            assert alt in text, f"Vorbedingung: {alt!r} fehlt im Teil {typ}"
            treffer += 1
            _setze_text(part, text.replace(alt, neu), part.get_content_charset() or "utf-8")
    assert treffer == 1, f"Vorbedingung: genau ein Teil {typ}, gefunden {treffer}"
    return msg.as_bytes()


def _klartext(eml: bytes) -> str:
    msg = email.message_from_bytes(eml)
    return next(p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8")
                for p in msg.walk() if p.get_content_type() == "text/plain")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_f001_ort_in_der_zeile_aber_nicht_an_ortsposition_exit_1(tmp_path, lang):
    """AC-4: der Ort steht noch in seiner Zeile, aber nicht vorn an der Ortsposition."""
    ort = _konfig("vergleich")["locations"][1]["name"]
    eml = _ersetze_in_teil(radar_vergleich_mail(lang), "text/plain", f"{ort} · ",
                           f"Zeile · {ort} ")
    zeile = next(z for z in _klartext(eml).splitlines() if ort in z)
    assert not zeile.strip().startswith(ort), "Vorbedingung: Ort nicht mehr vorn"
    assert ort in _betreff(eml), "Vorbedingung: Ort bleibt in der Betreff-Klammer"
    _scheitert(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("vergleich")), ort)


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
@pytest.mark.parametrize("teil,stelle", [("text/plain", "Klartext"), ("text/html", "HTML")])
def test_f002_nur_eine_fusszeilen_form_falsch_exit_1(draht, tmp_path, lang, kontext, teil, stelle):
    """AC-5/AC-6: Klartext- UND HTML-Fusszeile werden je fuer sich geprueft."""
    if kontext == "trip":
        eml, kopf, falsch = warn_trip_mail(draht, lang), _konfig("trip")["name"], FREMDER_TRIP
    else:
        eml, kopf, falsch = (warn_vergleich_mail(draht, lang), ORTE_WORT[lang],
                             _konfig("vergleich")["name"])
    eml = _ersetze_in_teil(eml, teil, f"{kopf} · {HERKUNFT[lang]}", f"{falsch} · {HERKUNFT[lang]}")
    lauf, out, log = _pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig(kontext))
    _scheitert(lauf, out, log, f"{kopf} · {HERKUNFT[lang]}", f"Fußzeile ({stelle})")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_f003_warn_vergleich_ohne_jeden_ort_exit_1(draht, tmp_path, lang):
    """AC-6: mindestens ein Ort des Vergleichs muss genannt sein."""
    ort = _konfig("vergleich")["locations"][0]["name"]
    eml = _ersetze_betreff(_ersetze_text(warn_vergleich_mail(draht, lang), ort, ""), ort, "")
    assert all(o["name"] not in t for o in _konfig("vergleich")["locations"]
               for t in _textteile(eml)), "Vorbedingung: kein Ort mehr genannt"
    _scheitert(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")), "kein Ort")


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", ["fremder_ort", "zeile_fehlt"])
def test_f003_nur_die_html_ortszeile_falsch_exit_1(draht, tmp_path, lang, fall):
    """AC-6: stimmt nur die Klartext-Ortszeile, faellt die Mail trotzdem durch."""
    ort = _konfig("vergleich")["locations"][0]["name"]
    if fall == "fremder_ort":
        alt, neu = f">{ort}</span>", f">{FREMDER_ORT}</span>"
    else:
        alt, neu = f">{ORTE_WORT[lang]}:</td>", ">Region:</td>"
    eml = _ersetze_in_teil(warn_vergleich_mail(draht, lang), "text/html", alt, neu)
    genannt = FREMDER_ORT if fall == "fremder_ort" else f"{ORTE_WORT[lang]}:"
    _scheitert(*_pruefe(tmp_path, OFFICIAL, eml, *_mit_konfig("vergleich")), "Orte (HTML)",
               genannt)


def test_f004_eine_minute_en_singular_besteht_plural_faellt_durch(tmp_path):
    """Handtabelle EN: 1 Minute = „1 minute“, nicht „1 minutes“."""
    konfig = _konfig_kopie(tmp_path, "trip", alert_cooldown_minutes=1)
    eml = radar_trip_mail("en", json.loads(konfig.read_text(encoding="utf-8")))
    assert any(f"{PRAEFIX['en']} 1 minute." in t for t in _textteile(eml)), "Vorbedingung"
    _besteht(*_pruefe(tmp_path, RADAR, eml, *_mit_konfig("trip", konfig)))
    falsch = _ersetze_text(eml, f"{PRAEFIX['en']} 1 minute.", f"{PRAEFIX['en']} 1 minutes.")
    _scheitert(*_pruefe(tmp_path, RADAR, falsch, *_mit_konfig("trip", konfig)),
               "'1 minute'", "'1 minutes'")


@pytest.mark.parametrize("pruefer", [RADAR, OFFICIAL])
def test_f006_kontext_ohne_konfig_ist_strukturpruefung_ohne_abgleich(draht, tmp_path, pruefer):
    """``--kontext`` allein: Strukturpruefung wie ohne Einstellung, Log
    ``einstellung_geprueft: false`` (zaehlt nicht fuer das Gate), Hinweis auf stderr."""
    eml = radar_trip_mail("de") if pruefer == RADAR else warn_trip_mail(draht, "de")
    lauf, out, log = _pruefe(tmp_path, pruefer, eml, "--kontext", "trip")
    _kein_argparse_fehler(out)
    assert lauf.returncode == 0, out
    assert HINWEIS_OHNE in lauf.stderr, lauf.stderr
    assert log is not None and log.get("einstellung_geprueft") is False, log
