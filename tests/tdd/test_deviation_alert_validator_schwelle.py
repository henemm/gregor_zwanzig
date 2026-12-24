"""TDD RED -- Abweichungs-Alarm-Prüfer kennt den Schwellen-Aufbau der echten Alarm-Mail (#3691).

Spec: docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md (AC-1..AC-8, AC-10).

Eingabe ist echte Renderer-Ausgabe: ``tests/fixtures/mail/deviation_alert_schwelle_*.eml``
entstehen aus dem Weg des Test-Alarms (#3441): Beispiel-Änderungen aus
``AlertTestService.beispiel_aenderungen`` (Schwellen-Regeln, |neu − alt| = 1,2 × Schwelle),
Projektion ``to_alert_message`` bzw. ``to_multi_point_alert_message`` (Argumente wie
``send_deviation_alert``/``build_deviation_message``), ``render_channel_texts`` mit
``TEST_PREFIX``, MIME aus ``build_mime_message``; Wetterreihen und feste Zeiten wie die
S1-Fixtures (``tests/helpers/gen_deviation_alert_fixtures.py``). Daneben je die Einstellung
(``*.konfig.json``, Persistenzformat), aus der die Mail entstand. Zwei Abweichungen vom
reinen Test-Alarm, beide über denselben Renderer: ``trip_unter`` trägt zusätzlich eine
Niederschlags-Änderung UNTER der Schwelle (|Δ| = 0,5 × S), ``misch`` zusätzlich ein
Ampel-Ereignis (``ampel_alarm._ereignis``, wie S1).

Verfälschungen per String-Ersetzung auf der echten Mail (beide Text-Teile, damit nur die
Schwellen-Prüfung und nicht der HTML/Text-Abgleich greift); der Prüfer läuft als Prozess
mit ``--eml`` aus einer Hook-Kopie (``validator_lauf``). Kein Mock-Theater.

Rot-Nachweis aus Nutzersicht: heute lehnt der Prüfer jede dieser echten, soll-gerechten
Mails ab ("kein Ereignis gefunden" bzw. "Kopfzeile ohne bekannte Metrik").

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese):
  CLI unverändert (``--eml --konfig --kontext trip|vergleich --lang``).
  Neues Modul ``.claude/hooks/_deviation_schwelle.py`` ohne Import aus ``src/`` (T6).
  Exit 1 nennt bei Schwellen-Verletzungen die Metrik (Kopfzeilen-Label der Mail) und die
  Werte der Stelle (z. B. Δ und Schwelle, Ist und Soll).
"""
from __future__ import annotations

import ast
import email
import importlib.util
import json
import os
import re
import subprocess
import sys
from email import policy
from pathlib import Path

import pytest
import yaml

from tests.helpers.mail_lang_fixture import _setze_text, lade, validator_lauf

NAME = "deviation_alert_mail_validator"
ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
PRUEFER = HOOKS / f"{NAME}.py"
MODUL = HOOKS / "_deviation_schwelle.py"
FIX = ROOT / "tests" / "fixtures" / "mail"
MAIL_VALIDATORS = ROOT / "docs" / "reference" / "mail_validators.md"
AUSNAHMEN = ROOT / "tests" / "unit" / "ein_katalog_ausnahmen.json"

S = "deviation_alert_schwelle_"
# Fixture -> (Konfiguration, Kontext, Sprache)
FAELLE = {
    f"{S}trip_einzel_de.eml": (f"{S}trip_einzel", "trip", "de"),
    f"{S}trip_einzel_en.eml": (f"{S}trip_einzel", "trip", "en"),
    f"{S}trip_ohne_regel_de.eml": (f"{S}trip_ohne_regel", "trip", "de"),
    f"{S}trip_mehr_de.eml": (f"{S}trip_mehr", "trip", "de"),
    f"{S}trip_unter_de.eml": (f"{S}trip_unter", "trip", "de"),
    f"{S}trip_nutzer_b_de.eml": (f"{S}trip_nutzer_b", "trip", "de"),
    f"{S}misch_de.eml": (f"{S}misch", "trip", "de"),
    f"{S}orte_de.eml": (f"{S}orte", "vergleich", "de"),
    f"{S}orte_en.eml": (f"{S}orte", "vergleich", "en"),
    f"{S}orte_nutzer_b_de.eml": (f"{S}orte_nutzer_b", "vergleich", "de"),
}
S1_FAELLE = {
    "deviation_alert_de.eml": ("deviation_alert_trip_a", "trip", "de"),
    "deviation_alert_en.eml": ("deviation_alert_trip_a", "trip", "en"),
    "deviation_alert_orte_de.eml": ("deviation_alert_orte", "vergleich", "de"),
}
EINZEL, EINZEL_EN = f"{S}trip_einzel_de.eml", f"{S}trip_einzel_en.eml"
MEHR, UNTER, MISCH = f"{S}trip_mehr_de.eml", f"{S}trip_unter_de.eml", f"{S}misch_de.eml"
ORTE, ORTE_EN = f"{S}orte_de.eml", f"{S}orte_en.eml"


def _konfig(stamm: str) -> Path:
    return FIX / f"{stamm}.konfig.json"


def _lauf(tmp_path, eml: bytes, fixture: str, konfig: Path | None = None, faelle=FAELLE):
    """Prüfer als Prozess mit Konfiguration, Kontext und Sprache des Falls."""
    assert PRUEFER.exists(), f"Prüfer fehlt: {PRUEFER.relative_to(ROOT)}"
    stamm, kontext, lang = faelle[fixture]
    lauf, log_dir = validator_lauf(tmp_path, NAME, eml, "--konfig", str(konfig or _konfig(stamm)),
                                   "--kontext", kontext, "--lang", lang)
    return lauf, lauf.stdout + lauf.stderr, log_dir


def _verfaelsche(eml: bytes, fn) -> bytes:
    """``fn(text) -> text`` auf HTML- und Text-Teil (Kopfzeilen der Mail bleiben)."""
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    for part in msg.walk():
        if part.get_content_type() in ("text/html", "text/plain"):
            text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
            neu = fn(text)
            assert neu != text, f"Vorbedingung: Verfälschung greift an der echten Mail ({part.get_content_type()})"
            _setze_text(part, neu, part.get_content_charset() or "utf-8")
    return msg.as_bytes()


def _ersetze(alt: str, neu: str, anzahl: int = 1):
    def fn(text: str) -> str:
        return text.replace(alt, neu, anzahl)
    return fn


def _betreff(eml: bytes, alt: str, neu: str) -> bytes:
    from email.header import Header, decode_header, make_header

    msg = email.message_from_bytes(eml, policy=policy.compat32)
    text = str(make_header(decode_header(msg["Subject"])))
    assert alt in text, f"Vorbedingung: {alt!r} im Betreff {text!r}"
    del msg["Subject"]
    msg["Subject"] = Header(text.replace(alt, neu, 1), "utf-8").encode()
    return msg.as_bytes()


def _konfig_kopie(tmp_path, quelle: Path, aendern) -> Path:
    daten = json.loads(quelle.read_text(encoding="utf-8"))
    vorher = json.dumps(daten, sort_keys=True)
    aendern(daten)
    assert json.dumps(daten, sort_keys=True) != vorher, "Vorbedingung: Konfig-Änderung greift"
    ziel = tmp_path / f"geaendert_{quelle.name}"
    ziel.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return ziel


def _zeile_mit(out: str, *teile: str) -> bool:
    """Eine Meldungszeile nennt alle ``teile`` (Stelle benannt, nicht nur irgendwo)."""
    return any(all(t in zeile for t in teile) for zeile in out.splitlines())


_NICHT_ERKANNT = ("Kopfzeile ohne bekannte Metrik", "kein Ereignis gefunden")


def _gezielt(out: str) -> None:
    """Die Ablehnung kommt aus der Schwellen-Prüfung der ERKANNTEN Mail, nicht daraus, dass der
    Prüfer den Aufbau gar nicht kennt (sonst bestünde die Probe auch ohne Schwellen-Zweig)."""
    treffer = [m for m in _NICHT_ERKANNT if m in out]
    assert not treffer, f"Prüfer erkennt den Schwellen-Aufbau nicht ({treffer}): {out}"


def _rot(lauf, out):
    assert lauf.returncode == 1, out
    assert "E2E bestanden" not in out, out
    _gezielt(out)


# =========================================================================== AC-1
@pytest.mark.parametrize("fixture", list(FAELLE))
def test_ac1_echte_schwellen_mail_besteht(tmp_path, fixture):
    lauf, out, log_dir = _lauf(tmp_path, lade(fixture), fixture)
    assert lauf.returncode == 0, out
    assert "E2E bestanden" in out
    logs = sorted(log_dir.glob("*_deviation_alert_validation.yaml"))
    assert logs, "kein YAML-Log geschrieben"
    daten = yaml.safe_load(logs[-1].read_text(encoding="utf-8"))
    assert daten["passed"] is True and daten["lang"] == FAELLE[fixture][2]


@pytest.mark.parametrize("fixture", list(S1_FAELLE))
def test_ac1_s1_fixtures_bleiben_exit_0(tmp_path, fixture):
    stamm = S1_FAELLE[fixture][0]
    lauf, out, _ = _lauf(tmp_path, lade(fixture), fixture, faelle=S1_FAELLE, konfig=_konfig(stamm))
    assert lauf.returncode == 0, out


# =========================================================================== AC-2
@pytest.mark.parametrize("fixture,alt,neu,metrik,soll", [
    (EINZEL, "40 km/h ↑ 100 km/h", "40 km/h ↓ 100 km/h", "Böen", "↑"),
    (EINZEL_EN, "40 km/h ↑ 100 km/h", "40 km/h ↓ 100 km/h", "Gusts", "↑"),
    (MEHR, "40 ↑ 100 km/h über", "40 ↓ 100 km/h über", "Böen", "↑"),
    (MEHR, "kein ↑ mittel über", "kein ↓ mittel über", "Gewitter", "↑"),
    (ORTE, "800 ↓ 320 m über", "800 ↑ 320 m über", "Nullgradgrenze", "↓"),
    (ORTE_EN, "2,000 ↓ 800 m above", "2,000 ↑ 800 m above", "Visib", "↓"),
], ids=["einzel_de", "einzel_en", "mehr_boeen", "mehr_gewitter_stufe", "orte_de", "orte_en"])
def test_ac2_pfeil_gegen_richtung_alt_neu(tmp_path, fixture, alt, neu, metrik, soll):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, metrik, soll), f"Meldung nennt nicht {metrik} mit Soll-Richtung {soll}: {out}"


# =========================================================================== AC-3
@pytest.mark.parametrize("fixture,alt,neu,nennt", [
    # Mehrfach: Urteilswort am Wert
    (MEHR, "40 ↑ 100 km/h über", "40 ↑ 100 km/h unter", ("Böen", "60", "50")),
    (ORTE_EN, "0 ↑ 24 km/h above", "0 ↑ 24 km/h below", ("Gusts", "24", "20")),
    # Einzel-Karte: Markierung und Seitenwort je einzeln
    (EINZEL, "über Alarm-Schwelle 50 km/h ✗", "über Alarm-Schwelle 50 km/h ✓", ("Böen", "60", "50")),
    (EINZEL, "über Alarm-Schwelle 50 km/h ✗", "unter Alarm-Schwelle 50 km/h ✗", ("Böen", "60", "50")),
    (EINZEL_EN, "above alert threshold 50 km/h ✗", "below alert threshold 50 km/h ✗",
     ("Gusts", "60", "50")),
    # Urteil widerspricht Δ gegen Schwelle (Schwelle größer als Δ, Urteil bleibt über)
    (MEHR, "Änderung 60 · Schwelle 50", "Änderung 60 · Schwelle 70", ("Böen", "60", "70")),
    (EINZEL, "über Alarm-Schwelle 50 km/h ✗", "über Alarm-Schwelle 70 km/h ✗", ("Böen", "60", "70")),
], ids=["mehr_urteil", "orte_en_urteil", "einzel_mark", "einzel_seite", "einzel_seite_en",
        "mehr_delta_unter_schwelle", "einzel_delta_unter_schwelle"])
def test_ac3_urteil_gegen_delta_und_schwelle(tmp_path, fixture, alt, neu, nennt):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, *nennt), f"Meldung nennt nicht {nennt}: {out}"


@pytest.mark.parametrize("schwelle,exit_soll", [("60", 0), ("61", 1), ("59", 0)])
def test_ac3_grenzfall_delta_gleich_schwelle_ist_ueber(tmp_path, schwelle, exit_soll):
    """Δ = 60: Schwelle 60 -> über (Δ ≥ S), 61 -> Urteil über ist falsch, 59 -> über."""
    mail = _verfaelsche(lade(MEHR), _ersetze("Änderung 60 · Schwelle 50",
                                             f"Änderung 60 · Schwelle {schwelle}"))
    lauf, out, _ = _lauf(tmp_path, mail, MEHR)
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        _gezielt(out)
        assert _zeile_mit(out, "Böen", "60", schwelle), out


def test_ac3_grenzfall_einzel_karte_delta_gleich_schwelle(tmp_path):
    """Einzel-Karte mit alt 50, neu 100, Δ 50 = Schwelle 50: über, ✗ -> Exit 0."""
    def fn(text: str) -> str:
        return text.replace("40 km/h", "50 km/h").replace("Änderung 60 km/h", "Änderung 50 km/h")
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(EINZEL), fn), EINZEL)
    assert lauf.returncode == 0, out


# =========================================================================== AC-4
@pytest.mark.parametrize("fixture,alt,neu,nennt", [
    (MEHR, "Änderung 60 · Schwelle 50", "Änderung 70 · Schwelle 50", ("Böen", "70", "60")),
    (EINZEL, "Änderung 60 km/h", "Änderung 65 km/h", ("Böen", "65", "60")),
    (MEHR, "Änderung 2 Stufen · Schwelle 1 Stufe", "Änderung 3 Stufen · Schwelle 1 Stufe",
     ("Gewitter", "3", "2")),
    (ORTE_EN, "Change 1,200 · Threshold 1,000", "Change 1,000 · Threshold 1,000",
     ("Visib", "1,000", "1,200")),
], ids=["mehr", "einzel", "gewitter_stufen", "orte_en_tausender"])
def test_ac4_betrag_ist_nicht_neu_minus_alt(tmp_path, fixture, alt, neu, nennt):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, *nennt), f"Meldung nennt nicht {nennt}: {out}"


@pytest.mark.parametrize("fixture,alt,neu,metrik,einheit", [
    (MEHR, "Änderung 2 Stufen · Schwelle 1 Stufe", "Änderung 2 km/h · Schwelle 1 Stufe",
     "Gewitter", "km/h"),
    (MEHR, "40 ↑ 100 km/h über", "40 ↑ 100 mm über", "Böen", "mm"),
    (EINZEL, "Böen · km/h", "Böen · mm", "Böen", "mm"),
    (ORTE, "0 ↑ 12 mm über", "0 ↑ 12 km/h über", "Niedersch", "km/h"),
], ids=["gewitter_km_h", "mehr_boeen_mm", "einzel_kopf_mm", "orte_niederschlag_km_h"])
def test_ac4_einheit_passt_nicht_zur_metrik(tmp_path, fixture, alt, neu, metrik, einheit):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, metrik, einheit), f"Meldung nennt nicht {metrik}/{einheit}: {out}"


@pytest.mark.parametrize("fixture,alt,neu", [
    (ORTE, "Innsbruck · Böen", "Bozen · Böen"),
    (ORTE_EN, "Lienz · Gusts", "Meran · Gusts"),
], ids=["de", "en"])
def test_ac4_orts_praefix_ist_kein_ort_des_vergleichs(tmp_path, fixture, alt, neu):
    fremd = neu.split(" · ")[0]
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, fremd), f"Meldung nennt den fremden Ort {fremd} nicht: {out}"


# =========================================================================== AC-5
def _ohne_html_zeile(label_html: str):
    """Ganze Einzel-Karten-Zeile (eigene Tabelle) aus dem HTML entfernen."""
    def fn(text: str) -> str:
        return re.sub(rf'<table role="presentation" width="100%"[^>]*><tr><td align="left"[^>]*>'
                      rf'{re.escape(label_html)}</td>.*?</table>', "", text, count=1, flags=re.S)
    return fn


@pytest.mark.parametrize("fixture,html_label,text_zeile,nennt", [
    (EINZEL, "Wo &amp; wann", "Wo & wann: Segment 2\n", "Wo & wann"),
    (EINZEL, "Änderung 60 km/h", "Änderung 60 km/h: über Alarm-Schwelle 50 km/h ✗\n", "Änderung"),
    (EINZEL_EN, "Where &amp; when", "Where & when: Segment 2\n", "Where & when"),
], ids=["wo_wann", "aenderung", "where_when_en"])
def test_ac5_einzel_karte_ohne_pflichtzeile(tmp_path, fixture, html_label, text_zeile, nennt):
    msg = email.message_from_bytes(lade(fixture), policy=policy.compat32)
    for part in msg.walk():
        typ = part.get_content_type()
        if typ not in ("text/html", "text/plain"):
            continue
        text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
        neu = _ohne_html_zeile(html_label)(text) if typ == "text/html" else text.replace(text_zeile, "", 1)
        assert neu != text, f"Vorbedingung: Zeile {nennt!r} im {typ} gefunden"
        _setze_text(part, neu, part.get_content_charset() or "utf-8")
    lauf, out, _ = _lauf(tmp_path, msg.as_bytes(), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, nennt), f"Meldung nennt die fehlende Zeile {nennt!r} nicht: {out}"


def _regel_aus(regel_id: str):
    def aendern(d):
        next(r for r in d["alert_rules"] if r["id"] == regel_id)["enabled"] = False
    return aendern


def _regel_weg(regel_id: str):
    def aendern(d):
        d["alert_rules"] = [r for r in d["alert_rules"] if r["id"] != regel_id]
    return aendern


@pytest.mark.parametrize("aendern,metrik", [
    (_regel_aus("r-gust"), "Böen"),
    (_regel_weg("r-precip"), "Niedersch"),
    (_regel_weg("r-thunder"), "Gewitter"),
], ids=["boeen_regel_aus", "niederschlag_regel_fehlt", "gewitter_regel_fehlt"])
def test_ac5_trip_metrik_ohne_aktive_regel_nicht_alarmfaehig(tmp_path, aendern, metrik):
    konfig = _konfig_kopie(tmp_path, _konfig(f"{S}trip_mehr"), aendern)
    lauf, out, _ = _lauf(tmp_path, lade(MEHR), MEHR, konfig=konfig)
    _rot(lauf, out)
    assert _zeile_mit(out, metrik), f"Meldung nennt {metrik} nicht: {out}"


def test_ac5_trip_ohne_aktive_regel_nur_boeen_erlaubt(tmp_path):
    """Rückfall (alert_test_service): ohne aktive Regel ist nur Böen alarmfähig."""
    ohne = _konfig(f"{S}trip_ohne_regel")
    assert not any(r["enabled"] for r in json.loads(ohne.read_text(encoding="utf-8"))["alert_rules"])
    gut, out_gut, _ = _lauf(tmp_path, lade(f"{S}trip_ohne_regel_de.eml"),
                            f"{S}trip_ohne_regel_de.eml", konfig=ohne)
    assert gut.returncode == 0, out_gut
    lauf, out, _ = _lauf(tmp_path, lade(f"{S}trip_nutzer_b_de.eml"), f"{S}trip_nutzer_b_de.eml",
                         konfig=ohne)
    _rot(lauf, out)
    assert _zeile_mit(out, "Niedersch") or _zeile_mit(out, "Gewitter"), out


def _level(metrik: str, wert: str):
    def aendern(d):
        d["display_config"].setdefault("metric_alert_levels", {})[metrik] = wert
    return aendern


def _abgewaehlt(schluessel: str):
    def aendern(d):
        d["display_config"]["active_metrics"].remove(schluessel)
    return aendern


def _auswahl(wert):
    def aendern(d):
        d["display_config"]["active_metrics"] = wert
    return aendern


_TEMP_MIN = {"metric_id": "temperature", "aggregation": "min"}
_ALLE = {"gust", "precipitation", "thunder", "temperature", "wind", "fresh_snow", "visibility",
         "freezing_level", "cape"}


# Soll von Hand (nicht aus AKTIV abgeleitet): Einstellung -> alarmfähige Größen.
@pytest.mark.parametrize("dc,soll", [
    ({}, _ALLE),
    ({"active_metrics": None}, _ALLE),
    ({"active_metrics": "gust_max_kmh"}, _ALLE),
    ({"active_metrics": []}, set()),
    ({"active_metrics": [_TEMP_MIN]}, {"temperature"}),
    ({"active_metrics": ["gust_max_kmh"]}, {"gust"}),
    ({"active_metrics": ["precip_sum_mm"]}, {"precipitation"}),
    ({"active_metrics": ["thunder_level_max"]}, {"thunder"}),
    ({"active_metrics": ["temp_min_c"]}, {"temperature"}),
    ({"active_metrics": ["temp_max_c"]}, {"temperature"}),
    ({"active_metrics": ["wind_max_kmh"]}, {"wind"}),
    ({"active_metrics": ["snow_new_sum_cm"]}, {"fresh_snow"}),
    ({"active_metrics": ["visibility_min_m"]}, {"visibility"}),
    ({"active_metrics": ["freezing_level_m"]}, {"freezing_level"}),
    ({"active_metrics": ["cape_max_jkg"]}, {"cape"}),
], ids=["fehlt", "null", "text_statt_liste", "leer", "objekt_temperatur", "boeen", "niederschlag",
        "gewitter", "temp_min", "temp_max", "wind", "neuschnee", "sicht", "nullgrad", "cape"])
def test_3964_vergleich_auswahl_bestimmt_alarmfaehige_groessen(dc, soll):
    spec = importlib.util.spec_from_file_location("deviation_schwelle_3964", MODUL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # uv_index hat keine Standardschwelle und ist deshalb nie alarmfähig.
    assert {m for m in _ALLE | {"uv_index"} if mod._vergleich_aktiv(dc, m)} == soll


@pytest.mark.parametrize("fixture,aendern,metrik", [
    (ORTE, _abgewaehlt("gust_max_kmh"), "Böen"),
    (ORTE, _abgewaehlt("thunder_level_max"), "Gewitter"),
    (ORTE_EN, _abgewaehlt("snow_new_sum_cm"), "Fresh snow"),
    (ORTE, _auswahl([]), "Böen"),
    (ORTE, _auswahl([_TEMP_MIN]), "Böen"),
], ids=["boeen_abgewaehlt", "gewitter_abgewaehlt", "neuschnee_abgewaehlt_en", "auswahl_leer",
        "nur_fremdes_objekt"])
def test_ac5_vergleich_metrik_abgeschaltet_nicht_alarmfaehig(tmp_path, fixture, aendern, metrik):
    konfig = _konfig_kopie(tmp_path, _konfig(f"{S}orte"), aendern)
    lauf, out, _ = _lauf(tmp_path, lade(fixture), fixture, konfig=konfig)
    _rot(lauf, out)
    assert _zeile_mit(out, metrik), f"Meldung nennt {metrik} nicht: {out}"
    # #3964 AC-4: Grund ist die fehlende Auswahl, nicht die alten Stufen.
    assert "active_metrics" in out and "metric_alert_levels" not in out, out


@pytest.mark.parametrize("auswahl_gesetzt", [True, False], ids=["gewaehlt", "nie_eingestellt"])
def test_3960_alte_stufe_off_schaltet_im_vergleich_nichts_ab(tmp_path, auswahl_gesetzt):
    """#3960 AC-6: Böen gewählt (bzw. Auswahl nie eingestellt) und alte Stufe „off“: das
    Ereignis ist gültig, über Alarm oder nicht entscheidet nur die Auswahl."""
    def aendern(d):
        _level("wind_gust", "off")(d)
        if not auswahl_gesetzt:
            del d["display_config"]["active_metrics"]
    konfig = _konfig_kopie(tmp_path, _konfig(f"{S}orte"), aendern)
    lauf, out, _ = _lauf(tmp_path, lade(ORTE), ORTE, konfig=konfig)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("fixture,alt,neu,nennt", [
    (MEHR, "3 Werte über der Alarm-Schwelle", "4 Werte über der Alarm-Schwelle", "4 Werte"),
    (MEHR, "↑ 3 über Schwelle", "↑ 4 über Schwelle", "4 über Schwelle"),
    (ORTE_EN, "16 values above the alert threshold", "17 values above the alert threshold",
     "17 values"),
], ids=["werte_zu_viel", "ueber_schwelle_zu_viel", "en_zu_viel"])
# Untergrenze bewusst nicht: S1 F016 laesst "N Werte ueber der Alarm-Schwelle" < Ereigniszahl zu.
def test_ac5_kopfzaehlung_passt_nicht(tmp_path, fixture, alt, neu, nennt):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, nennt), f"Meldung nennt die Zählung {nennt!r} nicht: {out}"


def test_ac5_kopfzaehlung_im_betreff(tmp_path):
    lauf, out, _ = _lauf(tmp_path, _betreff(lade(MEHR), "↑ 3 über Schwelle", "↑ 4 über Schwelle"), MEHR)
    _rot(lauf, out)
    assert _zeile_mit(out, "Betreff", "4 über Schwelle"), out


# =========================================================================== AC-6
@pytest.mark.parametrize("fixture,konfig,exit_soll", [
    (f"{S}trip_einzel_de.eml", f"{S}trip_einzel", 0),
    (f"{S}trip_nutzer_b_de.eml", f"{S}trip_nutzer_b", 0),
    (f"{S}trip_nutzer_b_de.eml", f"{S}trip_einzel", 1),
    (f"{S}trip_einzel_de.eml", f"{S}trip_nutzer_b", 1),
    (f"{S}orte_de.eml", f"{S}orte", 0),
    (f"{S}orte_nutzer_b_de.eml", f"{S}orte_nutzer_b", 0),
    (f"{S}orte_nutzer_b_de.eml", f"{S}orte", 1),
    (f"{S}orte_de.eml", f"{S}orte_nutzer_b", 1),
], ids=["trip_A_A", "trip_B_B", "trip_B_gegen_A", "trip_A_gegen_B",
        "orte_A_A", "orte_B_B", "orte_B_gegen_A", "orte_A_gegen_B"])
def test_ac6_zwei_nutzer_kreuzpruefung(tmp_path, fixture, konfig, exit_soll):
    lauf, out, _ = _lauf(tmp_path, lade(fixture), fixture, konfig=_konfig(konfig))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        _gezielt(out)


# =========================================================================== AC-7
@pytest.mark.parametrize("fixture,alt,neu,marke", [
    (MEHR, "Böen · Segment 2 · Änderung 60", "Hagel · Segment 2 · Änderung 60", "Hagel"),
    (EINZEL, "Böen · km/h", "Hagel · km/h", "Hagel"),
    (ORTE, "Innsbruck · Böen · Änderung", "Innsbruck · Hagel · Änderung", "Hagel"),
    (MEHR, "Gewitter · Segment 2 · Änderung 2 Stufen · Schwelle 1 Stufe",
     "Gewitter · Segment 2 · Wechsel 2 Stufen · Grenze 1 Stufe", "Wechsel"),
], ids=["mehr", "einzel", "orte", "schwellen_woerter_unbekannt"])
def test_ac7_kopfzeile_ohne_bekanntes_muster(tmp_path, fixture, alt, neu, marke):
    gut, out_gut, _ = _lauf(tmp_path, lade(fixture), fixture)
    assert gut.returncode == 0, f"Vorbedingung: dieselbe Mail unverändert Exit 0: {out_gut}"
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    assert lauf.returncode == 1, out
    assert _zeile_mit(out, "Kopfzeile ohne bekannte Metrik", marke), out


# =========================================================================== AC-8
_PRODUKT_VERFAELSCHT = """
import runpy, sys
sys.path.insert(0, {src!r})
from i18n import catalog as kat
import app.metric_catalog as mc
import services.alert_test_service as ats
import services.alert_preset as ap
texte = kat.get_catalog().texte
for lang in ("de", "en"):
    for k in list(texte[lang]):
        if k.startswith(("alarm.abweichung.", "alarm.einheit.stufe", "alarm.mail.wo_wann")):
            texte[lang][k] = "VERFAELSCHT " + texte[lang][k][::-1]
def _verboten(*a, **k):
    raise RuntimeError("Produkt-Soll benutzt (T6)")
mc.get_metric = mc.get_alert_label = _verboten
ats._RUECKFALL.threshold = 999.0
ap._PRESET_TABLE.clear()
sys.argv = [{skript!r}, *{argv!r}]
runpy.run_path({skript!r}, run_name="__main__")
"""


def _ohne_zeit(text: str) -> str:
    return re.sub(r"\d{4}-\d\d-\d\d[T ][\d:.]+", "<zeit>", text)


@pytest.mark.parametrize("fixture,fn", [
    (EINZEL, None),
    (ORTE_EN, None),
    (MEHR, _ersetze("40 ↑ 100 km/h über", "40 ↓ 100 km/h über")),
    (EINZEL, _ersetze("über Alarm-Schwelle 50 km/h ✗", "über Alarm-Schwelle 50 km/h ✓")),
], ids=["einzel_gut", "orte_en_gut", "mehr_pfeil_falsch", "einzel_mark_falsch"])
def test_ac8_verfaelschtes_produkt_soll_aendert_das_urteil_nicht(tmp_path, fixture, fn):
    eml = lade(fixture) if fn is None else _verfaelsche(lade(fixture), fn)
    lauf, out, _ = _lauf(tmp_path, eml, fixture)
    stamm, kontext, lang = FAELLE[fixture]
    kopie = tmp_path / "repo"
    skript = str(kopie / ".claude" / "hooks" / f"{NAME}.py")
    argv = ["--eml", str(tmp_path / f"{NAME}.eml"), "--konfig", str(_konfig(stamm)),
            "--kontext", kontext, "--lang", lang]
    code = _PRODUKT_VERFAELSCHT.format(src=str(ROOT / "src"), skript=skript, argv=argv)
    falsch = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            cwd=str(kopie), timeout=180,
                            env={**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "test-3691"})
    assert falsch.returncode == lauf.returncode, falsch.stdout + falsch.stderr
    assert _ohne_zeit(falsch.stdout + falsch.stderr) == _ohne_zeit(out)
    # Gute Mail besteht, verfälschte nicht -- sonst prüft diese Probe nichts.
    assert lauf.returncode == (0 if fn is None else 1), out
    if fn is not None:
        _gezielt(out)


def test_ac8_ratsche_kein_produktimport_im_schwellen_modul():
    from tests.helpers.katalog_verarbeitung_scan import scanne_validatoren

    assert MODUL.exists(), f"Modul fehlt: {MODUL.relative_to(ROOT)} (#3691)"
    assert scanne_validatoren([MODUL, PRUEFER]) == []
    eintraege = json.loads(AUSNAHMEN.read_text(encoding="utf-8"))["eintraege"]
    for pfad in (MODUL, PRUEFER):
        assert str(pfad.relative_to(ROOT)) not in eintraege, f"Ausnahmeliste gewachsen um {pfad.name}"


_PRODUKT_PAKETE = ("app", "output", "services", "i18n", "providers", "formatters", "utils", "api",
                   "src")


def test_ac8_schwellen_modul_importiert_nichts_aus_src():
    # doc-compliance-test: Import-Wächter (T6, ADR-0127); das Verhalten belegt die AC-8-Probe oben.
    assert MODUL.exists(), f"Modul fehlt: {MODUL.relative_to(ROOT)} (#3691)"
    baum = ast.parse(MODUL.read_text(encoding="utf-8"))
    importe = []
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            importe += [a.name for a in knoten.names]
        elif isinstance(knoten, ast.ImportFrom) and knoten.level == 0 and knoten.module:
            importe.append(knoten.module)
    verboten = [i for i in importe if i.split(".")[0] in _PRODUKT_PAKETE]
    assert verboten == [], f"Produktimport im Schwellen-Modul: {verboten}"
    quelltext = MODUL.read_text(encoding="utf-8")
    assert "sys.path" not in quelltext or "src" not in quelltext, "src-Pfad im Schwellen-Modul"


# =========================================================================== AC-10
def _abschnitt(text: str, kopf_muster: str) -> str:
    m = re.search(rf"^(#+)[^\n]*{kopf_muster}[^\n]*$", text, re.M)
    assert m, f"Überschrift mit {kopf_muster!r} fehlt"
    ebene = len(m.group(1))
    rest = text[m.end():]
    ende = re.search(rf"^#{{1,{ebene}}} ", rest, re.M)
    return rest[: ende.start()] if ende else rest


def test_ac10_mail_validators_beschreibt_schwellen_zweig():
    # doc-compliance-test: Doku-Aussage, Verhalten belegen AC-1..AC-7 und AC-11
    teil = _abschnitt(MAIL_VALIDATORS.read_text(encoding="utf-8"), r"deviation_alert_mail_validator\.py")
    for begriff in ("Schwelle", "Wo & wann", "unter Schwelle", "alert_rules", "metric_alert_levels",
                    "Misch", "_deviation_schwelle.py", "#3692"):
        assert begriff in teil, f"{begriff!r} fehlt im Abschnitt zum Abweichungs-Alarm-Prüfer"


# =========================================================================== Fix-Loop 1 (#3691)
# Adversary F001-F007: je Test eine Verfälschung, die eine einzelne Prüfstelle des
# Schwellen-Zweigs fängt (Mutationen M7a/b, M8a/b, M14, M16, M20-M24, M27, M33).
def _verfaelsche_teil(eml: bytes, typ: str, fn) -> bytes:
    """``fn`` nur auf EINEN Text-Teil (``text/html`` oder ``text/plain``)."""
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    getroffen = False
    for part in msg.walk():
        if part.get_content_type() == typ:
            text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
            neu = fn(text)
            assert neu != text, f"Vorbedingung: Verfälschung greift im {typ}"
            _setze_text(part, neu, part.get_content_charset() or "utf-8")
            getroffen = True
    assert getroffen, f"Vorbedingung: {typ} vorhanden"
    return msg.as_bytes()


# --- F001: Kernprüfung 8 "N über Schwelle" genau, auch nach UNTEN, je Quelle ---------------
@pytest.mark.parametrize("teil,art", [("text/html", "HTML"), ("text/plain", "Text")],
                         ids=["html", "text"])
def test_f001_ueber_schwelle_zu_wenig_je_teil(tmp_path, teil, art):
    """3 Schwellen-Ereignisse über -> "↑ 1 über Schwelle" in nur einem Teil ist Exit 1."""
    mail = _verfaelsche_teil(lade(MEHR), teil, _ersetze("↑ 3 über Schwelle", "↑ 1 über Schwelle"))
    lauf, out, _ = _lauf(tmp_path, mail, MEHR)
    _rot(lauf, out)
    assert _zeile_mit(out, f"{art}: Kopfzählung", "1 über Schwelle", "3"), out


def test_f001_ueber_schwelle_zu_wenig_im_betreff(tmp_path):
    lauf, out, _ = _lauf(tmp_path, _betreff(lade(MEHR), "↑ 3 über Schwelle", "↑ 1 über Schwelle"), MEHR)
    _rot(lauf, out)
    assert _zeile_mit(out, "Betreff", "1 über Schwelle", "3"), out


def test_f001_ueber_schwelle_unter_form_zaehlt_nicht(tmp_path):
    """trip_unter: 2 über + 1 unter Schwelle -> "↑ 3 über Schwelle" ist falsch (unter zählt nicht)."""
    mail = _verfaelsche(lade(UNTER), _ersetze("↑ 2 über Schwelle", "↑ 3 über Schwelle"))
    lauf, out, _ = _lauf(tmp_path, mail, UNTER)
    _rot(lauf, out)
    assert _zeile_mit(out, "Kopfzählung", "3 über Schwelle", "2"), out


@pytest.mark.parametrize("anzahl,exit_soll", [("1", 0), ("2", 1), ("0", 1)])
def test_f001_mischmail_ampel_zaehlt_nicht_ueber_schwelle(tmp_path, anzahl, exit_soll):
    """Mischmail: 1 Ampel- + 1 Schwellen-Ereignis über. "↑ 2 über Schwelle" (Ampel mitgezählt)
    besteht die S1-Obergrenze (2 Ereignisse), aber nicht die Schwellen-Zählung."""
    mail = lade(MISCH)
    if anzahl != "1":
        mail = _verfaelsche(mail, _ersetze("↑ 1 über Schwelle", f"↑ {anzahl} über Schwelle"))
    lauf, out, _ = _lauf(tmp_path, mail, MISCH)
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        _gezielt(out)
        assert _zeile_mit(out, "Kopfzählung", f"{anzahl} über Schwelle",
                          "1 Schwellen-Ereignisse"), out


# --- F006: "N Werte über der Alarm-Schwelle" = Zahl ALLER Ereignisse (Schwellen-Mail) -------
@pytest.mark.parametrize("fixture,alt,neu,nennt,soll", [
    (MEHR, "3 Werte über der Alarm-Schwelle", "1 Werte über der Alarm-Schwelle", "1 Werte", "3"),
    (UNTER, "3 Werte über der Alarm-Schwelle", "2 Werte über der Alarm-Schwelle", "2 Werte", "3"),
    (ORTE_EN, "16 values above the alert threshold", "15 values above the alert threshold",
     "15 values", "16"),
], ids=["mehr_zu_wenig", "unter_zaehlt_mit", "en_zu_wenig"])
def test_f006_werte_ueber_alarm_schwelle_genau_alle_ereignisse(tmp_path, fixture, alt, neu,
                                                               nennt, soll):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(fixture), _ersetze(alt, neu)), fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, "Kopfzählung", nennt, f"{soll} Ereignisse"), out


# --- F002: Rückfall-Regel je Hälfte -----------------------------------------------------------
OHNE = f"{S}trip_ohne_regel_de.eml"
FAELLE_OHNE = {OHNE: (f"{S}trip_ohne_regel", "trip", "de")}


def test_f002_rueckfall_boeen_mit_falscher_schwelle(tmp_path):
    """Ohne aktive Regel: Böen nur mit Rückfall-Schwelle 50. Schwelle 60 (Δ 60 bleibt über, ✗
    passt) ist Exit 1."""
    mail = _verfaelsche(lade(OHNE), _ersetze("über Alarm-Schwelle 50 km/h ✗",
                                             "über Alarm-Schwelle 60 km/h ✗"))
    lauf, out, _ = _lauf(tmp_path, mail, OHNE, faelle=FAELLE_OHNE)
    _rot(lauf, out)
    assert _zeile_mit(out, "Böen", "Rückfall-Schwelle", "60", "50"), out


def test_f002_rueckfall_nicht_boeen_mit_schwelle_50(tmp_path):
    """Ohne aktive Regel ist nur Böen alarmfähig, auch wenn die Schwelle 50 stimmt (Wind)."""
    mail = _verfaelsche(lade(OHNE), _ersetze("Böen · km/h", "Wind · km/h"))
    lauf, out, _ = _lauf(tmp_path, mail, OHNE, faelle=FAELLE_OHNE)
    _rot(lauf, out)
    assert _zeile_mit(out, "Wind", "nur Böen"), out


# --- F003: Orts-Präfix im Trip-Alarm -----------------------------------------------------------
def test_f003_orts_praefix_in_trip_mehrfach_mail(tmp_path):
    mail = _verfaelsche(lade(MEHR), _ersetze("Böen · Segment 2 · Änderung 60",
                                             "Innsbruck · Böen · Segment 2 · Änderung 60"))
    lauf, out, _ = _lauf(tmp_path, mail, MEHR)
    _rot(lauf, out)
    assert _zeile_mit(out, "Böen", "Innsbruck", "Trip-Alarm"), out


# --- F004: Stundenzeilen-Struktur und HTML = Text im Schwellen-Zweig ----------------------------
def test_f004_stundenzeilen_nicht_aufsteigend_im_schwellen_zweig(tmp_path):
    mail = _verfaelsche(lade(MEHR), _ersetze("09:00", "07:00"))
    lauf, out, _ = _lauf(tmp_path, mail, MEHR)
    _rot(lauf, out)
    assert _zeile_mit(out, "Böen", "nicht zeitlich aufsteigend", "07:00"), out


@pytest.mark.parametrize("fixture,alt,neu", [
    # Wert der Einzel-Karte "Wo & wann" (nicht im Kopfsatz, nicht in den Stunden)
    (EINZEL, "Segment 2</td>", "Segment 3</td>"),
    # Werte einer Mehrfach-Zeile, für sich stimmig (Δ 60, ↑, über)
    (MEHR, "40 ↑ 100 km/h über", "30 ↑ 90 km/h über"),
], ids=["einzel_wo_wann", "mehr_werte"])
def test_f004_nur_html_verfaelscht_html_und_text_weichen_ab(tmp_path, fixture, alt, neu):
    mail = _verfaelsche_teil(lade(fixture), "text/html", _ersetze(alt, neu))
    lauf, out, _ = _lauf(tmp_path, mail, fixture)
    _rot(lauf, out)
    assert _zeile_mit(out, "HTML und Text weichen ab"), out


# --- F005: Vergleich active_metrics -----------------------------------------------------------
_OHNE_BOEEN = ["thunder_level_max", "precip_sum_mm", "freezing_level_m", "temp_min_c",
               "temp_max_c", "wind_max_kmh", "visibility_min_m", "snow_new_sum_cm"]


def _aktiv(auswahl):
    def aendern(d):
        d["display_config"]["active_metrics"] = list(auswahl)
    return aendern


@pytest.mark.parametrize("auswahl,exit_soll", [
    (_OHNE_BOEEN + ["gust_max_kmh"], 0),
    (_OHNE_BOEEN, 1),
    (_OHNE_BOEEN + [{"metric_id": "gust", "aggregation": "max"}], 0),
], ids=["alle_gewaehlt", "boeen_nicht_gewaehlt", "boeen_als_objekt"])
def test_f005_vergleich_active_metrics_ohne_metrik_nicht_alarmfaehig(tmp_path, auswahl, exit_soll):
    konfig = _konfig_kopie(tmp_path, _konfig(f"{S}orte"), _aktiv(auswahl))
    lauf, out, _ = _lauf(tmp_path, lade(ORTE), ORTE, konfig=konfig)
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        _gezielt(out)
        assert _zeile_mit(out, "Böen", "active_metrics"), out
        assert not _zeile_mit(out, "Gewitter", "active_metrics"), out


# --- F007: Pfeil der UNTER-Form; Ortsliste aus der Stand-Zeile -----------------------------------
def test_f007_pfeil_in_unter_form_vertauscht(tmp_path):
    mail = _verfaelsche(lade(UNTER), _ersetze("1 → 3,5 mm", "1 ↑ 3,5 mm"))
    lauf, out, _ = _lauf(tmp_path, mail, UNTER)
    _rot(lauf, out)
    assert _zeile_mit(out, "Niedersch", "Pfeil ↑", "Soll-Pfeil →"), out


def test_f007_ort_nur_aus_der_stand_zeile_ist_ort_des_vergleichs(tmp_path):
    """Betreff nennt nur Innsbruck; Lienz steht allein in der Stand-Zeile und bleibt erlaubt."""
    lauf, out, _ = _lauf(tmp_path, _betreff(lade(ORTE), "[Innsbruck, Lienz]", "[Innsbruck]"), ORTE)
    assert lauf.returncode == 0, out
    assert "E2E bestanden" in out
