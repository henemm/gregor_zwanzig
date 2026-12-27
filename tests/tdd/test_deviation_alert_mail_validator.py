"""TDD RED -- Prüfer für den Abweichungs-Alarm (Mail) gegen die Einstellung (#3625, Epic #3585).

Spec: docs/specs/modules/feat_3585_s1_deviation_alert_validator.md (AC-1..AC-11, Test 1-11).

Eingabe ist echte Renderer-Ausgabe: ``tests/fixtures/mail/deviation_alert_*.eml`` entstehen
aus dem Versandpfad (Loader -> ``ampel_alarm._ereignis`` -> ``to_alert_message`` bzw.
``to_multi_point_alert_message`` mit ``_alert_format_modes``/``_alert_indicator_keys`` ->
``render_channel_texts`` -> ``build_mime_message``), daneben die Konfiguration, aus der sie
entstanden (``*.konfig.json``, Persistenzformat). Trip A: Böen Einfach, Niederschlag und
Temperatur Roh, Vorlage alpen-trekking; Trip B: Böen Roh, Niederschlag Einfach; Orte:
Vorlage allgemein; Trip C (Fix-Loop 2): acht Ereignisarten inkl. Entwarnung und Sprung;
Orte mit Gewitter. Verfälschungen per String-Ersetzung auf der echten Mail; der Prüfer läuft
als Prozess mit ``--eml`` aus einer Hook-Kopie (``validator_lauf``: Log in ``tmp_path``, nie
im Gate-Log). Mailvertrauen (Absender, Alter) wie bei Radar/Briefing nur im Postfach-Weg,
geprüft über die Naht ``fetch_latest_message(imap=...)``. Kein Mock-Theater.

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese):
  CLI ``--eml --konfig --kontext trip|vergleich --lang --to-contains --subject-contains``;
  Exit 0 nur mit „E2E bestanden“, 1 = Verletzung mit benannter Stelle, 2 = ungültiger Aufruf.
  ``fetch_latest_message`` und ``_write_validation_log(success, errors, ...)`` wie beim
  Radar-Prüfer; Log ``*_deviation_alert_validation.yaml`` mit ``validator``, ``passed``, ``lang``.
"""
from __future__ import annotations

import email
import imaplib
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from email import policy
from pathlib import Path

import pytest
import yaml

from tests.helpers.mail_lang_fixture import _setze_text, lade, validator_lauf

NAME = "deviation_alert_mail_validator"
ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
PRUEFER = HOOKS / f"{NAME}.py"
FIX = ROOT / "tests" / "fixtures" / "mail"
KONFIG_A = FIX / "deviation_alert_trip_a.konfig.json"
KONFIG_B = FIX / "deviation_alert_trip_b.konfig.json"
KONFIG_ORTE = FIX / "deviation_alert_orte.konfig.json"
DE, EN = "deviation_alert_de.eml", "deviation_alert_en.eml"
B, ORTE = "deviation_alert_nutzer_b_de.eml", "deviation_alert_orte_de.eml"


def _lauf(tmp_path, eml: bytes, *args: str):
    """Prüfer als Prozess; ohne Prüfer-Datei ROT statt still „Exit ungleich 0“."""
    assert PRUEFER.exists(), f"Prüfer fehlt: {PRUEFER.relative_to(ROOT)} (#3625)"
    lauf, log_dir = validator_lauf(tmp_path, NAME, eml, *args)
    return lauf, lauf.stdout + lauf.stderr, log_dir


def _trip(tmp_path, eml: bytes, *args: str, konfig: Path = KONFIG_A):
    return _lauf(tmp_path, eml, "--konfig", str(konfig), *args)


def _nennt(text: str, *alternativen: str) -> bool:
    return any(a.lower() in text.lower() for a in alternativen)


def _verfaelsche(eml: bytes, *, html=None, plain=None) -> bytes:
    """``html``/``plain``: ``fn(text) -> text`` je Text-Teil (Kopfzeilen bleiben)."""
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    for part in msg.walk():
        fn = {"text/html": html, "text/plain": plain}.get(part.get_content_type())
        if fn is not None:
            text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
            neu = fn(text)
            assert neu != text, "Vorbedingung: Verfälschung greift an der echten Mail"
            _setze_text(part, neu, part.get_content_charset() or "utf-8")
    return msg.as_bytes()


def _beide(fn) -> dict:
    return {"html": fn, "plain": fn}


def _kopf(eml: bytes, name: str, wert: str | None) -> bytes:
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    del msg[name]
    if wert is not None:
        msg[name] = wert
    return msg.as_bytes()


def _html_text(eml: bytes) -> str:
    msg = email.message_from_bytes(eml)
    return next(p.get_payload(decode=True).decode() for p in msg.walk()
                if p.get_content_type() == "text/html")


PUNKT = re.search(r'<span style="display:inline-block;width:10px[^"]*"></span>',
                  _html_text(lade(DE))).group()


def _konfig_kopie(tmp_path, quelle: Path, aendern) -> Path:
    daten = json.loads(quelle.read_text(encoding="utf-8"))
    aendern(daten)
    ziel = tmp_path / f"geaendert_{quelle.name}"
    ziel.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return ziel


# --------------------------------------------------------------------------- AC-1
@pytest.mark.parametrize("fixture,lang", [(DE, "de"), (EN, "en")])
def test_ac1_echte_trip_mail_besteht_mit_yaml_log(tmp_path, fixture, lang):
    lauf, out, log_dir = _trip(tmp_path, lade(fixture), "--lang", lang)
    assert lauf.returncode == 0, out
    assert "E2E bestanden" in out
    logs = sorted(log_dir.glob("*_deviation_alert_validation.yaml"), key=lambda p: p.stat().st_mtime)
    assert logs, f"kein Log deviation_alert_validation in {log_dir}"
    log = yaml.safe_load(logs[-1].read_text(encoding="utf-8"))
    assert log["validator"] == NAME and log["passed"] is True, log
    assert log["lang"] == lang, log


# --------------------------------------------------------------------------- AC-2
_EINFACH_ZU_ROH = {  # Böen (Einfach) -> Zahl
    "html": lambda h: re.sub(r"(<span[^>]*></span>) → (<span[^>]*></span>)", "31 → 52", h, count=1),
    "plain": lambda t: t.replace("08:00 | stark → sehr stark", "08:00 | 31 → 52", 1),
}
_ROH_ZU_EINFACH = {  # Niederschlag (Roh) -> Punkt bzw. Wort
    "html": lambda h: h.replace("0,2 → 1,6", f"{PUNKT} → {PUNKT}", 1),
    "plain": lambda t: t.replace("10:00 | 0,2 → 1,6", "10:00 | leicht → leicht", 1),
}


@pytest.mark.parametrize("teil", ["html", "plain"])
def test_ac2_zahl_statt_einfach_bei_boeen(tmp_path, teil):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **{teil: _EINFACH_ZU_ROH[teil]}))
    assert lauf.returncode == 1, out
    assert _nennt(out, "Böen", "gust") and _nennt(out, "Einfach", "simplified"), out


@pytest.mark.parametrize("teil", ["html", "plain"])
def test_ac2_einfach_statt_roh_bei_niederschlag(tmp_path, teil):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **{teil: _ROH_ZU_EINFACH[teil]}))
    assert lauf.returncode == 1, out
    assert _nennt(out, "Niedersch", "precipitation") and _nennt(out, "Roh", "raw"), out


# --------------------------------------------------------------------------- AC-3
# Handtabelle des TESTS (Vorlage alpen-trekking, docs ADR-0106): Böen oben gelb 35,
# orange 50; Temperatur unten orange -3 (oben >=, unten <).
@pytest.mark.parametrize("ersetzen", [
    lambda t: t.replace("gelb → orange", "gelb → rot"),
    lambda t: t.replace("gelb → orange", "gelb → rot").replace("von gelb auf orange", "von gelb auf rot"),
], ids=["nur_farbpaar", "satz_und_farbpaar"])
def test_ac3_falsche_kopfzeilen_farbe(tmp_path, ersetzen):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **_beide(ersetzen)))
    assert lauf.returncode == 1, out
    assert _nennt(out, "7,6", "7.6") and "rot" in out and "orange" in out, out


def test_ac3_falsche_farbe_englisch(tmp_path):
    falsch = _verfaelsche(lade(EN), **_beide(lambda t: t.replace("yellow → orange", "yellow → red")))
    lauf, out, _ = _trip(tmp_path, falsch, "--lang", "en")
    assert lauf.returncode == 1, out


# #3954: Grenze des PRODUKTS -- Puffer (Böen 3, Temperatur 1) und Rundungsbereich der
# Anzeige (± halbe letzte Stelle, beide ganzzahlig): Aufstieg grün -> orange erst ab
# Schwelle ± Puffer, ein angezeigter Wert steht für jeden Rohwert, der so gerundet wird.
@pytest.mark.parametrize("alt,neu,exit_soll", [
    ("→ 57 km/h", "→ 53 km/h", 0),   # orange 50 + Puffer 3: ab 53 orange
    ("→ 57 km/h", "→ 52 km/h", 1),   # 52 (roh 51,5..52,5) bleibt gelb
    ("32 km/h →", "35 km/h →", 0),   # angezeigte 35 kann roh 34,5 sein: grün möglich
    ("32 km/h →", "36 km/h →", 1),   # 36 (roh ab 35,5) ist gelb: grün ist falsch
    ("→ −4,0 °C", "→ −3,5 °C", 0),   # Bereich −4..−3 enthält −4 (orange −3 − Puffer 1)
    ("→ −4,0 °C", "→ −3,4 °C", 1),   # Bereich −3,9..−2,9: orange unmöglich
    ("→ −4,0 °C", "→ −3,0 °C", 1),   # unten genau auf -3: nicht orange, Soll gelb
])
def test_ac3_grenzwerte_der_handtabelle(tmp_path, alt, neu, exit_soll):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **_beide(lambda t: t.replace(alt, neu))))
    assert lauf.returncode == exit_soll, out


# --------------------------------------------------------------------------- AC-4
# Soll gemessen am Versandpfad (Fix-Loop 2, F011): ein Ereignis gibt es nur zu einer Metrik,
# deren "Alarm ab" nicht "nie" ist UND die in der Grundauswahl aktiv ist; ``alert_rules``
# und ``metric_alert_levels`` schalten keine Ampel-Metrik ein oder aus.
def _alarm_ab(mid: str, wert: str):
    def aendern(d):
        d["display_config"].setdefault("ampel", {}).setdefault("metrics", {})[mid] = {"alarm_ab": wert}
    return aendern


def _metrik_weg(mid: str):
    def aendern(d):
        d["display_config"]["metrics"] = [m for m in d["display_config"]["metrics"]
                                          if m["metric_id"] != mid]
    return aendern


@pytest.mark.parametrize("aendern,meldung", [
    (_alarm_ab("precipitation", "never"), "nie"),
    (lambda d: next(m for m in d["display_config"]["metrics"]
                    if m["metric_id"] == "precipitation").update(enabled=False), "ohne aktive Alarmquelle"),
    (_metrik_weg("precipitation"), "ohne aktive Alarmquelle"),
], ids=["alarm_ab_nie", "grundauswahl_aus", "nicht_in_der_grundauswahl"])
def test_ac4_ereignis_ohne_aktive_alarmquelle_trip(tmp_path, aendern, meldung):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == 1, out
    assert _nennt(out, "Niedersch") and "precipitation" in out and meldung in out, out
    assert "Böen" not in out and "Tagestief" not in out, out
    gegen, out2, _ = _trip(tmp_path, lade(DE))
    assert gegen.returncode == 0, out2


def _orte(tmp_path, eml: bytes, aendern, quelle: Path = KONFIG_ORTE):
    konfig = _konfig_kopie(tmp_path, quelle, aendern)
    return _lauf(tmp_path, eml, "--konfig", str(konfig), "--kontext", "vergleich")


def _auswahl(*eintraege):
    return lambda d: d["display_config"].update(active_metrics=list(eintraege))


@pytest.mark.parametrize("aendern,exit_soll", [
    (_auswahl("gust_max_kmh"), 1),                                       # Niederschlag nicht gewählt
    (_auswahl("gust_max_kmh", "temp_max_c"), 1),
    (_alarm_ab("precipitation", "never"), 1),
    (_auswahl("gust_max_kmh", "precip_sum_mm"), 0),
    (_auswahl({"metric_id": "gust", "aggregation": "max"},
              {"metric_id": "precipitation", "aggregation": "sum"}), 0),  # Neuformat
    (_auswahl({"metric_id": "gust", "aggregation": "max"},
              {"metric_id": "precipitation", "aggregation": "max"}), 1),  # unbekanntes Paar
    (lambda d: d["display_config"]["metric_alert_levels"].update(precipitation_sum="off"), 0),
    (lambda d: d["display_config"].update(active_metrics="gust_max_kmh"), 0),  # keine Liste = nie eingestellt
], ids=["nicht_gewaehlt", "andere_temperatur", "alarm_ab_nie", "gewaehlt", "neuformat",
        "neuformat_falsche_aggregation", "stufe_off_wirkt_nicht", "keine_liste"])
def test_ac4_ereignis_ohne_aktive_alarmquelle_orte(tmp_path, aendern, exit_soll):
    lauf, out, _ = _orte(tmp_path, lade(ORTE), aendern)
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "Niedersch" in out and "precipitation" in out and "Böen" not in out, out


# --------------------------------------------------------------------------- AC-5
def _zeile_dazu(h: str) -> str:
    zeile = re.search(r"<tr><td [^>]*>15:00</td>.*?</tr>", h).group()
    return h.replace(zeile, zeile + zeile.replace(">15:00<", ">16:00<"), 1)


def _tausch(text: str, a: str, b: str) -> str:
    return text.replace(a, "\0", 1).replace(b, a, 1).replace("\0", b, 1)


_STRUKTUR = {
    "mehr_als_6_zeilen": ({
        "html": _zeile_dazu,
        "plain": lambda t: t.replace("15:00 | stark → sehr stark\n",
                                     "15:00 | stark → sehr stark\n16:00 | stark → sehr stark\n", 1),
    }, ("Böen", "gust")),
    "nicht_aufsteigend": ({
        "html": lambda h: _tausch(h, ">08:00<", ">09:00<"),
        "plain": lambda t: _tausch(t, "08:00 | stark", "09:00 | stark"),
    }, ("Böen", "gust")),
    "kappungshinweis_fehlt": ({
        "html": lambda h: re.sub(r'<tr><td colspan="2"[^>]*>betroffen 08:00–16:00</td></tr>', "", h),
        "plain": lambda t: t.replace("betroffen 08:00–16:00\n", ""),
    }, ("Böen", "gust")),
    "ueberschrift_ohne_vorher": (_beide(lambda t: t.replace("0,2 → ", "")),
                                 ("Niedersch", "precipitation")),
}


@pytest.mark.parametrize("fall", list(_STRUKTUR))
def test_ac5_strukturverletzung_benennt_die_stelle(tmp_path, fall):
    ersetzungen, metrik = _STRUKTUR[fall]
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **ersetzungen))
    assert lauf.returncode == 1, f"{fall}: {out}"
    assert _nennt(out, *metrik), f"{fall}: {out}"


# --------------------------------------------------------------------------- AC-6
@pytest.mark.parametrize("kontext", [("--kontext", "vergleich"), ()], ids=["option", "betreff"])
def test_ac6_orte_roh_ohne_punkt_besteht(tmp_path, kontext):
    lauf, out, _ = _lauf(tmp_path, lade(ORTE), "--konfig", str(KONFIG_ORTE), *kontext)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("ersetzen", [
    {"html": lambda h: h.replace("31 → 52", f"{PUNKT} → {PUNKT}", 1)},
    {"plain": lambda t: t.replace("08:00 | 31 → 52", "08:00 | mäßig → stark", 1)},
], ids=["punkt_html", "wort_klartext"])
def test_ac6_orte_mit_einfach_form_scheitert(tmp_path, ersetzen):
    lauf, out, _ = _lauf(tmp_path, _verfaelsche(lade(ORTE), **ersetzen),
                         "--konfig", str(KONFIG_ORTE), "--kontext", "vergleich")
    assert lauf.returncode == 1, out


def test_ac6_trip_mail_als_vergleich_geprueft_besteht_nicht(tmp_path):
    lauf, out, _ = _trip(tmp_path, lade(DE), "--kontext", "vergleich")
    assert lauf.returncode != 0, out


# --------------------------------------------------------------------------- AC-7
@pytest.mark.parametrize("eml", [
    lambda: lade("radar_alert_de.eml"), lambda: lade("briefing_full_de.eml"),
    lambda: lade("compare_de.eml"), lambda: _kopf(lade(DE), "X-GZ-Mail-Type", None),
    lambda: _kopf(lade(DE), "X-GZ-Mail-Type", "trip-briefing"),
], ids=["radar", "briefing", "compare", "ohne_kopf", "falscher_kopf"])
def test_ac7_fremder_mailtyp_ist_kein_bestehen(tmp_path, eml):
    lauf, out, _ = _trip(tmp_path, eml())
    assert lauf.returncode == 1, out
    assert "deviation-alert" in out and "E2E bestanden" not in out, out


def test_ac7_nicht_lesbare_eml_ist_ungueltiger_aufruf_exit_2(tmp_path):
    assert PRUEFER.exists(), "Prüfer fehlt (#3625)"
    lauf = subprocess.run([sys.executable, str(PRUEFER), "--eml", str(tmp_path / "fehlt.eml"),
                           "--konfig", str(KONFIG_A)], capture_output=True, text=True,
                          cwd=str(tmp_path), timeout=120,
                          env={**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "test-3625"})
    assert lauf.returncode == 2 and "E2E bestanden" not in lauf.stdout, lauf.stdout + lauf.stderr


def test_ac7_leeres_postfach_bleibt_value_error_vertrag():
    # Vertrag: KeineAlarmMail ist ein ValueError (Aufrufer, die ValueError fangen, bleiben gültig)
    with pytest.raises(ValueError):
        _modul().fetch_latest_message(imap=_Postfach([]))


def _log_eintraege(log_repo: Path) -> list[dict]:
    return [yaml.safe_load(p.read_text(encoding="utf-8"))
            for p in (log_repo / ".claude" / "workflows" / "_log").glob("*deviation_alert_validation*.yaml")]


@pytest.mark.parametrize("mails", [
    lambda: [],
    lambda: [_kopf(lade(DE), "X-GZ-Mail-Type", "trip-briefing"), lade("radar_alert_de.eml")],
], ids=["leeres_postfach", "nur_fremde_mailtypen"])
def test_ac7_keine_mail_im_postfach_ist_exit_1(monkeypatch, tmp_path, capsys, mails):
    # AC-7 / Impl. Details 5: keine Abweichungs-Alarm-Mail geprüft => Exit 1 (nicht 0, nicht 2)
    monkeypatch.setenv("GZ_VALIDATOR_MAIL_FROM", DIENST)
    mod = _modul()
    postfach = _Postfach(mails())
    monkeypatch.setattr(mod, "_open_test_imap", lambda: postfach)
    code = _hauptlauf(monkeypatch, mod, tmp_path, "--konfig", str(KONFIG_A))
    out = capsys.readouterr()
    text = out.out + out.err
    assert code == 1, text
    assert "keine Abweichungs-Alarm-Mail geprüft" in text and "E2E bestanden" not in text, text
    logs = _log_eintraege(tmp_path)
    assert logs and all(e["passed"] is False for e in logs), logs
    assert any("keine Abweichungs-Alarm-Mail geprüft" in str(e["errors"]) for e in logs), logs


def test_ac7_einzige_alarm_mail_mit_fremdem_absender_bleibt_exit_2(monkeypatch, tmp_path, capsys):
    # AC-8: verworfen wegen Vertrauen ist keine "keine Mail"-Lage, sondern unvertrauenswürdig
    monkeypatch.setenv("GZ_VALIDATOR_MAIL_FROM", DIENST)
    mod = _modul()
    fremd = _kopf(lade(DE), "From", "Gregor <angreifer@example.org>")
    briefing = _kopf(lade(DE), "X-GZ-Mail-Type", "trip-briefing")
    monkeypatch.setattr(mod, "_open_test_imap", lambda: _Postfach([fremd, briefing]))
    code = _hauptlauf(monkeypatch, mod, tmp_path, "--konfig", str(KONFIG_A))
    out = capsys.readouterr()
    assert code == 2, out
    assert "ABSENDER" in out.out + out.err and "E2E bestanden" not in out.out, out


@pytest.mark.parametrize("alter_s,muster", [(5 * 86400, "Minuten alt"), (None, "INTERNALDATE")],
                         ids=["zu_alt", "ohne_serverzeit"])
def test_ac8_alte_alarm_mail_im_hauptlauf_bleibt_exit_2(monkeypatch, tmp_path, capsys, alter_s, muster):
    # Unvertrauenswürdig wegen Alter ist kein "keine Mail" (Exit 1), sondern Exit 2
    monkeypatch.setenv("GZ_VALIDATOR_MAIL_FROM", DIENST)
    mod = _modul()
    monkeypatch.setattr(mod, "_open_test_imap", lambda: _Postfach([lade(DE)], alter_s))
    code = _hauptlauf(monkeypatch, mod, tmp_path, "--konfig", str(KONFIG_A))
    out = capsys.readouterr()
    text = out.out + out.err
    assert code == 2, text
    assert muster in text and "E2E bestanden" not in text, text
    logs = _log_eintraege(tmp_path)
    assert logs and all(e["passed"] is False for e in logs), logs


# --------------------------------------------------------------------------- AC-8
DIENST = "gregor_zwanzig@henemm.com"


def _modul():
    assert PRUEFER.exists(), "Prüfer fehlt (#3625)"
    sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location("deviation_validator_3625", PRUEFER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Postfach:
    """IMAP-Gegenstelle (Muster test_mail_frische_2035): INTERNALDATE im Präfix."""

    def __init__(self, mails: list[bytes], alter_s: float | None = 60):
        self.mails, self.alter_s = mails, alter_s

    def select(self, _box="INBOX"):
        return "OK", [str(len(self.mails)).encode()]

    def search(self, _c, *_k):
        return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.mails)))]

    def fetch(self, mid, teil):
        roh = self.mails[int(mid) - 1]
        if "HEADER" not in teil:
            return "OK", [(b"1", roh)]
        prefix = b"1 (BODY[HEADER] {1}"
        if self.alter_s is not None:
            zeit = imaplib.Time2Internaldate(time.time() - self.alter_s).encode()
            prefix = b"1 (INTERNALDATE " + zeit + b" BODY[HEADER] {1}"
        return "OK", [(prefix, roh.split(b"\n\n", 1)[0] + b"\n\n"), b")"]

    def close(self):
        pass

    def logout(self):
        pass


def _vertrauen():
    sys.path.insert(0, str(HOOKS))
    import _mail_trust
    return _mail_trust.Vertrauen(frozenset({DIENST}), None)


def test_ac8_dienst_absender_und_frische_mail_wird_gewaehlt():
    msg = _modul().fetch_latest_message(imap=_Postfach([lade(DE)]), vertrauen=_vertrauen())
    assert msg["X-GZ-Mail-Type"] == "deviation-alert"


def test_ac8_fremder_absender_wird_verworfen():
    fremd = _kopf(lade(DE), "From", "Gregor <angreifer@example.org>")
    with pytest.raises(ValueError, match="ABSENDER"):
        _modul().fetch_latest_message(imap=_Postfach([fremd]), vertrauen=_vertrauen())


@pytest.mark.parametrize("alter_s,muster", [(5 * 86400, "Minuten alt"), (None, "INTERNALDATE")])
def test_ac8_alte_mail_oder_ohne_serverzeit_wird_abgelehnt(alter_s, muster):
    with pytest.raises(ValueError, match=muster):
        _modul().fetch_latest_message(imap=_Postfach([lade(DE)], alter_s))


@pytest.mark.parametrize("args", [("--kontext", "quatsch"), ("--konfig", "/nicht/da.json")],
                         ids=["kontext", "konfig_fehlt"])
def test_ac8_ungueltiger_aufruf_exit_2(tmp_path, args):
    vorne = () if args[0] == "--konfig" else ("--konfig", str(KONFIG_A))
    lauf, out, _ = _lauf(tmp_path, lade(DE), *vorne, *args)
    assert lauf.returncode == 2, out


def test_ac8_unlesbare_konfig_exit_2(tmp_path):
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("{kein json", encoding="utf-8")
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=kaputt)
    assert lauf.returncode == 2, out


# --------------------------------------------------------------------------- AC-9
_PRODUKT_VERFAELSCHT = """
import runpy, sys
sys.path.insert(0, {src!r})
import app.ampel as va, app.ampel_templates as vt, app.metric_catalog as mc
import output.renderers.email.helpers as eh
for vorlage in vt.AMPEL_TEMPLATES.values():
    for eintrag in vorlage["metrics"].values():
        for seite in ("upper", "lower"):
            for k, v in list((eintrag.get(seite) or {{}}).items()):
                if v is not None:
                    eintrag[seite][k] = v * 3 + 7
def _verboten(*a, **k):
    raise RuntimeError("Produkt-Soll benutzt (T6)")
va.resolve_ampel = va.schwellen_aus_ampel = va.template_id_for = _verboten
mc.get_metric = mc.get_alert_label = _verboten
eh._AMPEL_CAPABLE_METRIC_IDS = frozenset()
sys.argv = [{skript!r}, *{argv!r}]
runpy.run_path({skript!r}, run_name="__main__")
"""


def _ohne_zeit(text: str) -> str:
    return re.sub(r"\d{4}-\d\d-\d\d[T ][\d:.]+", "<zeit>", text)


@pytest.mark.parametrize("eml", [lambda: lade(DE), lambda: _verfaelsche(
    lade(DE), **_beide(lambda t: t.replace("gelb → orange", "gelb → rot")))], ids=["gut", "falsch"])
def test_ac9_verfaelschte_produktlisten_aendern_das_urteil_nicht(tmp_path, eml):
    lauf, out, _ = _trip(tmp_path, eml())
    kopie = tmp_path / "repo"
    skript = str(kopie / ".claude" / "hooks" / f"{NAME}.py")
    argv = ["--eml", str(tmp_path / f"{NAME}.eml"), "--konfig", str(KONFIG_A)]
    code = _PRODUKT_VERFAELSCHT.format(src=str(ROOT / "src"), skript=skript, argv=argv)
    falsch = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            cwd=str(kopie), timeout=180,
                            env={**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "test-3625"})
    assert falsch.returncode == lauf.returncode, falsch.stdout + falsch.stderr
    assert _ohne_zeit(falsch.stdout + falsch.stderr) == _ohne_zeit(out)


def test_ac9_ratsche_kein_produktimport_im_pruefer():
    from tests.helpers.katalog_verarbeitung_scan import scanne_validatoren

    assert PRUEFER.exists(), "Prüfer fehlt (#3625)"
    assert scanne_validatoren([PRUEFER]) == []


# --------------------------------------------------------------------------- AC-10
@pytest.mark.parametrize("fixture,konfig,exit_soll", [
    (DE, KONFIG_A, 0), (B, KONFIG_B, 0), (B, KONFIG_A, 1), (DE, KONFIG_B, 1),
], ids=["A_gegen_A", "B_gegen_B", "B_gegen_A", "A_gegen_B"])
def test_ac10_zwei_nutzer_kreuzpruefung(tmp_path, fixture, konfig, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(fixture), konfig=konfig)
    assert lauf.returncode == exit_soll, out


# --------------------------------------------------------------------------- AC-11
def _registrierte(modul: str, liste: str) -> set[str]:
    try:
        mod = importlib.import_module(f"tests.tdd.{modul}")
    except pytest.skip.Exception as grund:  # Plugin-Sonde der Log-Suite
        pytest.skip(str(grund))
    return {eintrag[0].removesuffix(".py") for eintrag in getattr(mod, liste)}



def test_ac11_jeder_mail_pruefer_ist_registriert():
    pruefer = {p.stem for p in HOOKS.glob("*mail_validator.py")} | {"email_spec_validator"}
    assert NAME in pruefer, "Prüfer fehlt (#3625)"
    for modul, liste in [("test_validator_log_unique_filenames", "_VALIDATORS"),
                         ("test_validator_log_shared_repo_path", "_VALIDATORS"),
                         ("test_validatoren_lang_pflicht", "FAELLE")]:
        assert pruefer <= _registrierte(modul, liste), f"{modul}.{liste}: {pruefer - _registrierte(modul, liste)}"


# =========================================================================== Fix-Loop 1
# Adversary-Findings F001-F010 (docs/artifacts/feat-3585-alarm-mail-soll/adversary-dialog.md).
# Soll jeweils von Hand im Test; Konfig-Varianten = echte Fixture mit JSON-Änderung.
def _betreff(eml: bytes, alt: str, neu: str) -> bytes:
    from email.header import Header, decode_header, make_header

    msg = email.message_from_bytes(eml, policy=policy.compat32)
    text = str(make_header(decode_header(msg["Subject"])))
    assert alt in text, f"Vorbedingung: {alt!r} im Betreff {text!r}"
    del msg["Subject"]
    msg["Subject"] = Header(text.replace(alt, neu, 1), "utf-8").encode()
    return msg.as_bytes()


def _boeen_tabelle(fn):
    """``fn`` nur auf die Stundentabelle des ersten Ereignisses (Böen) im HTML."""
    def wirkt(h: str) -> str:
        tab = re.search(r'<table[^>]*margin:4px 0 8px[^>]*>.*?</table>', h, re.S).group()
        return h.replace(tab, fn(tab), 1)
    return wirkt


_ZAHLEN = "31 → 52"


def _spans_zu(text: str, ersatz: str, zeit: str) -> str:
    """Ampelpunkte der Stundenzeile ``zeit`` (beide Teile des Paars) -> ``ersatz``."""
    zeile = re.search(rf"<tr><td [^>]*>{zeit}</td>.*?</tr>", text).group()
    neu = re.sub(r"(<td [^>]*>)<span.*</span>(</td></tr>)$", rf"\g<1>{ersatz}\g<2>", zeile)
    assert neu != zeile
    return text.replace(zeile, neu, 1)


def _regel_dazu(metric: str):
    def aendern(d):
        d["alert_rules"].append({"id": f"r-{metric}", "kind": "absolute", "metric": metric,
                                 "threshold": 1, "unit": "", "severity": "warning",
                                 "enabled": True, "channels": ["email"]})
    return aendern


def _gewitter_punkt(d):
    """Gewitter-Zelle der E-Mail auf Symbol: Trip-HTML zeigt den Ampelpunkt (Fix-Loop 2:
    gemessen, bei Zelle Roh zeigt das Produkt auch im HTML Stufenwörter)."""
    next(r for r in d["display_config"]["placements"]["rows"]
         if r["metric_id"] == "thunder")["formats"]["email"] = "symbol"


def _ohne_tabelle(*aenderungen):
    """Altbestand: ``placements`` entfernt, danach je Metrik Feld-Änderungen."""
    def aendern(d):
        dc = d["display_config"]
        dc.pop("placements")
        for mid, felder in aenderungen:
            eintrag = next(m for m in dc["metrics"] if m["metric_id"] == mid)
            if felder is None:
                dc["metrics"].remove(eintrag)
            else:
                eintrag.update(felder)
    return aendern


# --------------------------------------------------------------------------- F001
def test_f001_mail_ohne_ereignis_besteht_nicht(tmp_path):
    leer = _verfaelsche(lade(DE), html=lambda h: "<html><body><p>leer</p></body></html>",
                        plain=lambda t: "leer\n")
    leer = _betreff(leer, "3 Änderungen seit dem Briefing", "Abweichung")
    lauf, out, _ = _trip(tmp_path, leer)
    assert lauf.returncode == 1, out
    assert "kein Ereignis" in out, out


_TAGESTIEF_TEXT = ("Tagestief von grün auf orange verschärft: 5,0 °C → −4,0 °C · Segment 2 · "
                   "stärkste Stunde 09:00: grün → orange\nStunden (vorher → jetzt)\n"
                   "08:00 | 5,0 → -1,0\n09:00 | 5,0 → -4,0\n10:00 | 5,0 → -2,0\n")


def _ohne_tagestief_html(h: str) -> str:
    return re.sub(r'<table(?:(?!</table>).)*?Tagestief.*?</table><table[^>]*margin:4px 0 8px.*?</table>',
                  "", h, count=1, flags=re.S)


@pytest.mark.parametrize("teil", ["html", "plain"])
def test_f001_ein_teil_verliert_ein_ereignis(tmp_path, teil):
    fn = {"html": _ohne_tagestief_html, "plain": lambda t: t.replace(_TAGESTIEF_TEXT, "", 1)}[teil]
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **{teil: fn}))
    assert lauf.returncode == 1, out
    assert "Tagestief" in out, out


def test_f001_beide_teile_verlieren_ein_ereignis_gegen_kopfzaehlung(tmp_path):
    falsch = _verfaelsche(lade(DE), html=_ohne_tagestief_html,
                          plain=lambda t: t.replace(_TAGESTIEF_TEXT, "", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "3 Änderungen" in out, out


@pytest.mark.parametrize("ort", ["koerper", "nur_html", "nur_html_entity", "nur_text", "betreff"])
def test_f001_kopfzaehlung_passt_nicht_zur_ereigniszahl(tmp_path, ort):
    sieben = lambda t: t.replace("3 Änderungen", "7 Änderungen")  # noqa: E731
    if ort == "betreff":
        falsch = _betreff(lade(DE), "3 Änderungen", "4 Änderungen")
    else:
        entity = lambda h: h.replace("3 Änderungen", "7 &Auml;nderungen")  # noqa: E731
        teile = {"koerper": _beide(sieben), "nur_html": {"html": sieben},
                 "nur_html_entity": {"html": entity}, "nur_text": {"plain": sieben}}
        falsch = _verfaelsche(lade(DE), **teile[ort])
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert _nennt(out, "7 Änderungen", "7 &Auml;nderungen", "4 Änderungen"), out


@pytest.mark.parametrize("anzahl,exit_soll", [("4", 1), ("3", 0), ("2", 0)])
def test_f001_ueber_schwelle_zaehlt_hoechstens_alle_ereignisse(tmp_path, anzahl, exit_soll):
    # "N über Schwelle" zählt nur die Ereignisse über der Alarm-Schwelle: N <= Ereigniszahl.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "3 Änderungen seit dem Briefing", f"{anzahl} über Schwelle")))
    lauf, out, _ = _trip(tmp_path, mail)
    assert lauf.returncode == exit_soll, out


@pytest.mark.parametrize("plain", [
    lambda t: t.replace("11:00 | 0,2 → 2,4\n", "", 1),
    lambda t: t.replace("· Segment 2 · stärkste Stunde 15:00", "· Segment 3 · stärkste Stunde 15:00", 1),
], ids=["stunde_fehlt_im_text", "satz_anders_im_text"])
def test_f001_text_zeigt_anderes_ereignis_als_html(tmp_path, plain):
    # Jeder Teil für sich ist stimmig; nur der Abgleich HTML gegen Text findet es.
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), plain=plain))
    assert lauf.returncode == 1, out
    assert "HTML und Text weichen ab" in out, out


def test_f001_text_zeigt_anderes_farbpaar_bei_gewitter(tmp_path):
    # Gewitter hat keine Grenzprüfung; ohne Farbwörter im Satz fängt nur der Abgleich das Paar.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "Böen von grün auf orange verschärft", "Gewitter stärker")))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _gewitter_punkt)
    gut, out_gut, _ = _trip(tmp_path, mail, konfig=konfig)
    assert gut.returncode == 0, out_gut
    falsch = _verfaelsche(mail, plain=lambda t: t.replace("15:00: grün → orange", "15:00: grün → rot", 1))
    lauf, out, _ = _trip(tmp_path, falsch, konfig=konfig)
    assert lauf.returncode == 1, out
    assert "HTML und Text weichen ab" in out, out


def test_f001_kopfzaehlung_englisch(tmp_path):
    falsch = _verfaelsche(lade(EN), **_beide(lambda t: t.replace("3 changes", "2 changes")))
    lauf, out, _ = _trip(tmp_path, falsch, "--lang", "en")
    assert lauf.returncode == 1, out


# --------------------------------------------------------------------------- F002
def test_f002_kopfzeile_ohne_bekannte_metrik(tmp_path):
    falsch = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Hagel von grün")))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "ohne bekannte Metrik" in out and "Hagel" in out, out


def test_f002_gewitter_html_punkt_text_wort_besteht(tmp_path):
    # Gewitter (#3515): HTML Ampelpunkt (Zelle Symbol), Text immer Stufenwort.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _gewitter_punkt)
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("teil", ["html", "plain"])
def test_f002_gewitter_mit_zahl_scheitert(tmp_path, teil):
    ersetzen = {"html": _boeen_tabelle(lambda t: _spans_zu(t, _ZAHLEN, "08:00")),
                "plain": lambda t: t.replace("08:00 | stark → sehr stark", "08:00 | 31 → 52", 1)}
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    mail = _verfaelsche(mail, **{teil: ersetzen[teil]})
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _gewitter_punkt)
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == 1, out
    assert "Gewitter" in out and "08:00" in out, out


def test_f002_gewitter_text_mit_punkt_statt_wort_ist_kein_bestehen(tmp_path):
    # Text-Teil kennt keinen Punkt: das Stufenwort ist Pflicht, eine Zahl dort ist falsch.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    mail = _verfaelsche(mail, plain=lambda t: t.replace("15:00 | stark → sehr stark", "15:00 | 3 → 4", 1))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _gewitter_punkt)
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == 1, out


# --------------------------------------------------------------------------- F003
# Handtabelle des TESTS (ADR-0106): radtour Niederschlag oben 0,5/2/5 -> 2,2 orange, 7,6 rot
# (Mail sagt gelb -> orange). allgemein Böen oben 30/45/60 -> 32 gelb (Mail sagt grün).
# Rückfall wie das Produkt: ampel.template vor preset_name vor profil; ein Trip hat kein
# Feld ``profil`` (aggregation.profile zählt NICHT) -> allgemein.
def _ohne_abo_vorlage(d):
    d["display_config"].pop("ampel", None)


@pytest.mark.parametrize("aendern,exit_soll,vorlage", [
    (lambda d: None, 0, None),
    (_ohne_abo_vorlage, 1, "allgemein"),
    (lambda d: (_ohne_abo_vorlage(d), d["display_config"].update(preset_name="radtour")), 1, "radtour"),
    (lambda d: d["display_config"].update(preset_name="radtour"), 0, None),
    (lambda d: (_ohne_abo_vorlage(d), d.update(profil="alpen-trekking")), 1, "allgemein"),
    (lambda d: d["display_config"]["ampel"].update(template="gibt-es-nicht"), 1, "allgemein"),
], ids=["abo_vorlage", "trip_ohne_vorlage_allgemein", "preset_name", "abo_vor_preset",
        "trip_profil_zaehlt_nicht", "unbekannte_vorlage_allgemein"])
def test_f003_rueckfallkette_der_vorlage_trip(tmp_path, aendern, exit_soll, vorlage):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if vorlage:
        assert f"Vorlage {vorlage}" in out, out


# Orte-Mail (Böen 32 -> 57 gelb -> orange, Niederschlag 2,2 -> 7,6 gelb -> orange):
# allgemein passt; radtour Böen 35/50/65 -> 32 grün; alpen-trekking Böen 35/50/70 -> 32 grün;
# wandern Böen 40/60/75 -> 32 grün.
@pytest.mark.parametrize("aendern,exit_soll,vorlage", [
    (lambda d: (_ohne_abo_vorlage(d), d.update(profil="radtour")), 1, "radtour"),
    (lambda d: (_ohne_abo_vorlage(d), d.update(profil=" Summer_Trekking ")), 1, "alpen-trekking"),
    (lambda d: (_ohne_abo_vorlage(d), d.update(profil="quatsch")), 0, None),
    (lambda d: (_ohne_abo_vorlage(d), d.update(profil="radtour"),
                d["display_config"].update(preset_name="allgemein")), 0, None),
], ids=["profil", "profil_gross_mit_leerzeichen", "unbekanntes_profil_allgemein", "preset_vor_profil"])
def test_f003_rueckfallkette_der_vorlage_orte(tmp_path, aendern, exit_soll, vorlage):
    konfig = _konfig_kopie(tmp_path, KONFIG_ORTE, aendern)
    lauf, out, _ = _lauf(tmp_path, lade(ORTE), "--konfig", str(konfig), "--kontext", "vergleich")
    assert lauf.returncode == exit_soll, out
    if vorlage:
        assert f"Vorlage {vorlage}" in out, out


def _abo(mid: str, **seiten):
    def aendern(d):
        d["display_config"]["ampel"].setdefault("metrics", {})[mid] = seiten
    return aendern


@pytest.mark.parametrize("aendern,exit_soll,metrik", [
    # Böen oben 30/45/55: 32 gelb, 57 rot (Mail grün -> orange)
    (_abo("gust", upper={"yellow": 30, "orange": 45, "red": 55}), 1, "Böen"),
    # Seite offen (null): Böen immer grün
    (_abo("gust", upper=None), 1, "Böen"),
    # Temperatur unten -10/-5/6: 5 gelb, -4 gelb (Mail grün -> orange)
    (_abo("temperature", lower={"red": -10, "orange": -5, "yellow": 6}), 1, "Tagestief"),
    # nur die untere Seite geändert: obere Seite bleibt Vorlage
    (_abo("gust", lower={"red": None, "orange": None, "yellow": None}), 0, None),
], ids=["upper", "upper_offen", "lower", "lower_laesst_upper"])
def test_f003_abo_abweichung_je_seite(tmp_path, aendern, exit_soll, metrik):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if metrik:
        assert metrik in out, out


def test_f003_abo_abweichung_rettet_fremde_vorlage(tmp_path):
    # radtour allein: Niederschlag Soll orange -> rot; die Abweichung 1/5/15 stellt gelb -> orange her.
    def aendern(d):
        d["display_config"]["ampel"] = {"template": "radtour", "metrics": {
            "precipitation": {"upper": {"yellow": 1, "orange": 5, "red": 15}}}}
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == 0, out
    ohne, out2, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(
        tmp_path, KONFIG_A, lambda d: d["display_config"]["ampel"].update(template="radtour")))
    assert ohne.returncode == 1 and "Vorlage radtour" in out2, out2


def test_f003_farbwort_im_satz_passt_nicht_zum_farbpaar(tmp_path):
    falsch = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün auf", "Böen von gelb auf")))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "Farbwörter im Satz" in out, out


# --------------------------------------------------------------------------- F004 / F009
# Soll wie der Versandpfad (_alert_format_modes): zwei Formen an der E-Mail-Stelle haben nur
# Böen, Wind, Niederschlag, Regenwahrscheinlichkeit; Temperatur ist dort immer Roh.
# Mit Tabelle: E-Mail-Zelle der Zeile (fehlt = Roh). Ohne Tabelle: Eintrag in metrics,
# format_mode vor use_friendly_format=False, ohne Angabe Einfach; kein/aus Eintrag = Roh.
_NIEDERSCH_ROH = ("precipitation", {"use_friendly_format": False})


@pytest.mark.parametrize("aendern,exit_soll,metrik", [
    (_ohne_tabelle(_NIEDERSCH_ROH), 0, None),
    (_ohne_tabelle(), 1, "Niedersch"),
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"format_mode": "raw"})), 1, "Böen"),
    (_ohne_tabelle(("precipitation", {"format_mode": "raw", "use_friendly_format": True}),
                   ("gust", {"format_mode": "simplified", "use_friendly_format": False})), 0, None),
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", None)), 1, "Böen"),
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"enabled": False})), 1, "Böen"),
    # nur morgens an, aber ``enabled: false``: der Alarm kennt nur ``enabled`` (F011) -> kein Ereignis
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"enabled": False, "morning_enabled": True})), 1, "Böen"),
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"morning_enabled": False, "evening_enabled": False})),
     1, "Böen"),
    (_ohne_tabelle(_NIEDERSCH_ROH, ("temperature", {"format_mode": "simplified"})), 0, None),
], ids=["altbestand", "altbestand_standard_einfach", "format_mode_raw", "format_mode_vor_flag",
        "ohne_eintrag_roh", "eintrag_aus_roh", "nur_morgens_an", "beide_briefings_aus",
        "temperatur_bleibt_roh"])
def test_f004_altbestand_ohne_tabelle(tmp_path, aendern, exit_soll, metrik):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if metrik:
        assert metrik in out, out


def _zeile(mid: str, email_form):
    def aendern(d):
        rows = d["display_config"]["placements"]["rows"]
        row = next(r for r in rows if r["metric_id"] == mid)
        if email_form is None:
            rows.remove(row)
        else:
            row["formats"]["email"] = email_form
    return aendern


def _metrik_aus(mid: str):
    def aendern(d):
        next(m for m in d["display_config"]["metrics"] if m["metric_id"] == mid)["enabled"] = False
    return aendern


@pytest.mark.parametrize("aendern,exit_soll", [
    (_zeile("gust", None), 1),                 # Zeile fehlt = Roh
    (_zeile("temperature", "simplified"), 0),  # Temperatur hat an der E-Mail-Stelle nur Roh
    (_zeile("wind", "scale"), 0),              # kein Einfach-Wert: Roh (Wind nicht in der Mail)
    (_metrik_aus("gust"), 1),                  # nicht in der Grundauswahl: Roh trotz Zeile
], ids=["zeile_fehlt", "temperatur_einfach_wirkt_nicht", "fremder_wert", "grundauswahl_aus"])
def test_f004_tabelle_email_stelle(tmp_path, aendern, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out


def test_f004_roh_zahl_mit_ampelpunkt_ist_in_trip_mail_kein_soll(tmp_path):
    # Roh zeigt im Versandpfad nie einen Ampelpunkt (Punkt nur bei Einfach, #3122).
    falsch = _verfaelsche(lade(B), html=lambda h: h.replace(_ZAHLEN, f"31{PUNKT} → 52{PUNKT}", 1))
    lauf, out, _ = _trip(tmp_path, falsch, konfig=KONFIG_B)
    assert lauf.returncode == 1, out
    assert "Roh (Zahl mit Ampelpunkt)" in out, out


# --------------------------------------------------------------------------- F005
@pytest.mark.parametrize("ersetzen", [
    {"html": _boeen_tabelle(lambda t: _spans_zu(t, _ZAHLEN, "15:00"))},
    {"plain": lambda t: t.replace("15:00 | stark → sehr stark", "15:00 | 32 → 57", 1)},
    {"html": _boeen_tabelle(lambda t: re.sub(r"<span[^>]*></span>", "31", t, count=1))},
    {"plain": lambda t: t.replace("08:00 | stark → sehr stark", "08:00 | 31 → sehr stark", 1)},
], ids=["letzte_zeile_html", "letzte_zeile_text", "nur_vorher_html", "nur_vorher_text"])
def test_f005_form_jeder_zeile_und_beider_paarteile(tmp_path, ersetzen):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **ersetzen))
    assert lauf.returncode == 1, out
    assert _nennt(out, "15:00", "08:00") and "Böen" in out, out


# --------------------------------------------------------------------------- F006
def test_f006_postfach_ueberspringt_fremden_mailtyp():
    neuer_fremd = _kopf(lade(DE), "X-GZ-Mail-Type", "trip-briefing")
    msg = _modul().fetch_latest_message(imap=_Postfach([lade(DE), neuer_fremd]), vertrauen=_vertrauen())
    assert msg["X-GZ-Mail-Type"] == "deviation-alert"


@pytest.mark.parametrize("args,exit_soll", [
    (("--lang", "en"), 1),
    (("--to-contains", "jemand-anders@"), 1),
    (("--subject-contains", "Etappe 9"), 1),
    (("--lang", "de", "--to-contains", "golden@", "--subject-contains", "Segment 2"), 0),
], ids=["falsche_sprache", "falscher_empfaenger", "falscher_betreff", "alles_passt"])
def test_f006_eml_auswahl_filter(tmp_path, args, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), *args)
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "AUSWAHL" in out, out


# --------------------------------------------------------------------------- F007
def test_f007_log_bei_verletzung_passed_false(tmp_path):
    falsch = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("gelb → orange", "gelb → rot")))
    lauf, out, log_dir = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    logs = sorted(log_dir.glob("*_deviation_alert_validation.yaml"), key=lambda p: p.stat().st_mtime)
    assert logs, f"kein Log in {log_dir}"
    log = yaml.safe_load(logs[-1].read_text(encoding="utf-8"))
    assert log["passed"] is False and log["error_count"] >= 1 and log["errors"], log


# --------------------------------------------------------------------------- F008
def test_f008_hinweiszeile_ohne_kappung(tmp_path):
    notiz_html = '<tr><td colspan="2">betroffen 10:00–12:00</td></tr>'

    def html(h):
        zeile = re.search(r"<tr><td [^>]*>12:00</td><td [^>]*>0,2 → 1,8</td></tr>", h).group()
        return h.replace(zeile, zeile + notiz_html, 1)
    falsch = _verfaelsche(lade(DE), html=html,
                          plain=lambda t: t.replace("12:00 | 0,2 → 1,8\n", "12:00 | 0,2 → 1,8\nbetroffen 10:00–12:00\n", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "Niedersch" in out and "Hinweiszeile" in out, out


def test_f008_sechs_zeilen_im_gleichen_takt_brauchen_keinen_hinweis(tmp_path):
    # Kappung erkennbar nur an ungleichen Abständen; 08..13 lückenlos ist keine Kappung.
    tausch = [("11:00", "10:00"), ("12:00", "11:00"), ("14:00", "12:00"), ("15:00", "13:00")]

    def html(tab):
        for a, b in tausch:
            tab = tab.replace(f">{a}<", f">{b}<", 1)
        return re.sub(r'<tr><td colspan="2"[^>]*>betroffen 08:00–16:00</td></tr>', "", tab)

    def plain(t):
        for a, b in tausch:
            t = t.replace(f"{a} | stark", f"{b} | stark", 1)
        return t.replace("betroffen 08:00–16:00\n", "", 1)
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), html=_boeen_tabelle(html), plain=plain))
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("fixture,alt,neu,lang", [
    (DE, "Segment 2 ·", "Ziel ·", "de"), (EN, "Segment 2 ·", "Destination ·", "en"),
], ids=["ziel", "destination"])
def test_f008_betreff_ziel_ist_trip(tmp_path, fixture, alt, neu, lang):
    lauf, out, _ = _trip(tmp_path, _betreff(lade(fixture), alt, neu), "--lang", lang)
    assert lauf.returncode == 0, out


def _metrik_dazu(mid: str):
    return lambda d: d["display_config"]["metrics"].append({"metric_id": mid, "enabled": True})


def _beides(*aenderungen):
    def aendern(d):
        for a in aenderungen:
            a(d)
    return aendern


@pytest.mark.parametrize("aendern,exit_soll", [
    (lambda d: None, 1),                                                  # Vorlage: UV "Alarm ab" nie
    (_metrik_dazu("uv_index"), 1),
    (_alarm_ab("uv_index", "orange"), 1),                                 # nicht in der Grundauswahl
    (_beides(_alarm_ab("uv_index", "orange"), _metrik_dazu("uv_index")), 0),
], ids=["vorlage_nie", "nur_grundauswahl", "nur_alarm_ab", "alarm_ab_und_grundauswahl"])
def test_f008_uv_index_braucht_alarm_ab_und_grundauswahl(tmp_path, aendern, exit_soll):
    # alpen-trekking UV oben 6/8/10: 2,2 grün, 7,6 gelb.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "Niederschlag von gelb auf orange", "UV-Index von grün auf gelb").replace("gelb → orange", "grün → gelb")))
    lauf, out, _ = _trip(tmp_path, mail, konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "UV-Index" in out and "uv_index" in out, out


@pytest.mark.parametrize("aendern,exit_soll", [
    (_metrik_dazu("visibility"), 0), (lambda d: None, 1), (_regel_dazu("visibility"), 1),
    (_beides(_metrik_dazu("visibility"), _alarm_ab("visibility", "never")), 1),
], ids=["in_grundauswahl", "nicht_gewaehlt", "nur_alarmregel_wirkt_nicht", "alarm_ab_nie"])
def test_f008_sicht_braucht_grundauswahl(tmp_path, aendern, exit_soll):
    # alpen-trekking Sicht unten 100/300/1000: 2,2 und 7,6 rot.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "Niederschlag von gelb auf orange verschärft", "Sicht von rot auf rot gesunken").replace(
        "gelb → orange", "rot → rot")))
    lauf, out, _ = _trip(tmp_path, mail, konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "Sicht" in out and "visibility" in out, out


# --------------------------------------------------------------------------- F010
def _briefing_pruefer():
    sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location("briefing_validator_3625", HOOKS / "briefing_mail_validator.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("fixture,zustaendig", [
    (DE, "deviation_alert_mail_validator.py"), ("compare_de.eml", "email_spec_validator.py"),
], ids=["abweichungs_alarm", "vergleich"])
def test_f010_briefing_pruefer_verweist_auf_den_zustaendigen(fixture, zustaendig):
    ok, fehler = _briefing_pruefer().validate_message(email.message_from_bytes(lade(fixture)))
    assert ok is False, fehler
    assert any("uebersprungen" in f and f"zuständig: {zustaendig}" in f for f in fehler), fehler


# =========================================================================== Fix-Loop 2
# Adversary-Findings F011-F017 (Runden 3/4). Neue echte Renderer-Mails (Generator
# tests/helpers/gen_deviation_alert_fixtures.py): Trip C (alpen-trekking, Wind Einfach,
# UV "Alarm ab" orange) mit acht Ereignisarten -- Gewitter, Niederschlag-Sprung rot -> rot,
# Wind, Tageshöchst, Neuschnee, Sicht, UV (Kappung), Entwarnung Böen; Orte mit Gewitter.
C_DE, C_EN, ORTE_G = "deviation_alert_c_de.eml", "deviation_alert_c_en.eml", "deviation_alert_orte_gewitter_de.eml"
KONFIG_C = FIX / "deviation_alert_trip_c.konfig.json"
KONFIG_ORTE_G = FIX / "deviation_alert_orte_gewitter.konfig.json"


# --------------------------------------------------------------------------- F011
@pytest.mark.parametrize("aendern,exit_soll", [
    (lambda d: d.update(alert_rules=[]), 0),                                  # Ampel-Welt ohne Regeln
    (lambda d: (d.update(alert_rules=[]),
                d["display_config"].update(metric_alert_levels={"wind_gust": "off"})), 0),
    (lambda d: [r.update(enabled=False) for r in d["alert_rules"]], 0),
    (lambda d: (d.update(alert_rules=[]), d["report_config"].update(alert_on_changes=False)), 0),
    # ohne Ampel-Abo: offen nur über Preset, aktive Regel oder alert_on_changes; die alten
    # Stufen metric_alert_levels sind keine Alarmquelle mehr (#3960, AC-5)
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(preset_name="alpen-trekking"),
                d.update(alert_rules=[])), 0),
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(preset_name="alpen-trekking"),
                d.update(alert_rules=[]), d["report_config"].update(alert_on_changes=False)), 1),
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(
        preset_name="alpen-trekking", metric_alert_levels={"wind_gust": "standard"}),
        d.update(alert_rules=[]), d["report_config"].update(alert_on_changes=False)), 1),
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(
        preset_name="alpen-trekking", alert_preset="standard"),
        d.update(alert_rules=[]), d["report_config"].update(alert_on_changes=False)), 0),
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(
        preset_name="alpen-trekking", alert_preset="deaktiviert"),
        d.update(alert_rules=[]), d["report_config"].update(alert_on_changes=False)), 1),
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(preset_name="alpen-trekking"),
                d["report_config"].update(alert_on_changes=False)), 0),           # Regel r-gust aktiv
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(preset_name="alpen-trekking"),
                d.pop("report_config"), d.update(alert_rules=[])), 1),  # Versandpfad überspringt (F020)
    (lambda d: (d["display_config"].pop("ampel"), d["display_config"].update(preset_name="alpen-trekking"),
                d["report_config"].pop("alert_on_changes"), d.update(alert_rules=[])), 0),  # Standard: an
], ids=["regeln_leer", "nur_metric_alert_levels", "regeln_aus", "regeln_leer_aenderungen_aus",
        "ohne_ampel_aenderungen_an", "ohne_ampel_keine_quelle", "ohne_ampel_stufen",
        "ohne_ampel_preset", "ohne_ampel_preset_deaktiviert", "ohne_ampel_aktive_regel",
        "ohne_report_config", "alert_on_changes_fehlt"])
def test_f011_ereignisse_ohne_alert_rules_wie_das_produkt(tmp_path, aendern, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "ohne aktive Alarmquelle" in out, out


def _temperatur(aendern_eintrag):
    def aendern(d):
        aendern_eintrag(d["display_config"]["metrics"])
    return aendern


@pytest.mark.parametrize("aendern,exit_soll", [
    (_temperatur(lambda ms: ms.append({"metric_id": "temperature_cold", "enabled": False})), 1),
    (_temperatur(lambda ms: (next(m for m in ms if m["metric_id"] == "temperature").update(enabled=False),
                             ms.append({"metric_id": "temperature_cold", "enabled": True}))), 0),
    (_temperatur(lambda ms: next(m for m in ms if m["metric_id"] == "temperature").update(enabled=False)), 1),
    (_temperatur(lambda ms: ms.append({"metric_id": "temperature_cold", "enabled": True})), 0),
], ids=["kaelte_verbindlich_abgewaehlt", "nur_kaelte_an", "temperatur_aus", "beide_an"])
def test_f011_tagestief_folgt_temperatur_oder_kaelte(tmp_path, aendern, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "Tagestief" in out and "Böen" not in out and "Niedersch" not in out, out


def test_f011_metrik_ohne_jede_aktivierung(tmp_path):
    aendern = _beides(lambda d: d.update(alert_rules=[]), _alarm_ab("precipitation", "never"),
                      _metrik_weg("precipitation"))
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == 1, out
    assert "Niedersch" in out and "precipitation" in out, out


@pytest.mark.parametrize("wert,exit_soll", [("yellow", 0), ("red", 0), ("never", 1), ("orange", 0)])
def test_f011_alarm_ab_des_abos_vor_der_vorlage(tmp_path, wert, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, _alarm_ab("gust", wert)))
    assert lauf.returncode == exit_soll, out


# Drift-Wache der Aktivierungsregel gegen das Produkt (Test darf src importieren, der Prüfer
# nicht -- T6): feste Zufallskonfigurationen, Soll = ``alarmfaehige_felder`` des Versandpfads.
_FELD_ZU_LABEL = {"temp_max_c": ("temperature", "oben"), "temp_min_c": ("temperature", "unten"),
                  "wind_max_kmh": ("wind", "oben"), "gust_max_kmh": ("gust", "oben"),
                  "precip_sum_mm": ("precipitation", "oben"), "snow_new_sum_cm": ("fresh_snow", "oben"),
                  "visibility_min_m": ("visibility", "unten"), "uv_index_max": ("uv_index", "oben"),
                  "thunder_level_max": ("thunder", "stufe"),
                  # #3944: beide Grenzen alarmieren nach Farbwechsel.
                  "freezing_level_m": ("freezing_level", "beide"),
                  "snowfall_limit_m": ("snowfall_limit", "beide"),
                  "snow_depth_cm": ("snow_depth", "unten"),  # #3945
                  "temp_night_min_c": ("temperature_night", "beide")}
_AMPEL_IDS = ["temperature", "wind", "gust", "precipitation", "thunder", "visibility", "uv_index",
              "fresh_snow", "freezing_level", "snowfall_limit", "snow_depth",
              "temperature_night"]


def _zufall_ampel(rnd, dc: dict) -> None:
    if rnd.random() < 0.25:
        dc.pop("ampel", None)
        return
    amp = {"template": rnd.choice(["alpen-trekking", "wandern", "wintersport", "radtour", "gibt-es-nicht"])}
    mets = {}
    for m in rnd.sample(_AMPEL_IDS, rnd.randint(0, 3)):
        ab = rnd.choice([None, "never", "orange", "red"] + ([] if m == "thunder" else ["yellow"]))
        mets[m] = {} if ab is None else {"alarm_ab": ab}
    if mets:
        amp["metrics"] = mets
    dc["ampel"] = amp


def _zufall_trip(rnd) -> dict:
    d = json.loads(KONFIG_A.read_text(encoding="utf-8"))
    d["aggregation"]["profile"] = rnd.choice(["summer_trekking", "wandern", "wintersport", "allgemein"])
    w = rnd.random()
    if w < 0.06:
        d.pop("display_config")
    elif w < 0.1:
        d["display_config"] = {"placements": d["display_config"]["placements"]}  # nur die Tabelle
    elif w < 0.13:
        d["display_config"] = None
    else:
        dc = d["display_config"]
        r = rnd.random()
        if r < 0.1:
            dc["metrics"] = []
        elif r < 0.15:
            dc.pop("metrics")
        else:
            ids = ["temperature_cold", "rain_probability", *_AMPEL_IDS]
            dc["metrics"] = [rnd.choice([m, {"metric_id": m}, {"metric_id": m, "enabled": True},
                                         {"metric_id": m, "enabled": False}, {"metric_id": m, "enabled": None}])
                             for m in rnd.sample(ids, rnd.randint(0, len(ids)))]
        for m in dc.get("metrics") or []:
            if isinstance(m, dict) and rnd.random() < 0.4:
                m.update(rnd.choice([{"format_mode": "raw"}, {"format_mode": "simplified"},
                                     {"format_mode": "gibt-es-nicht"}, {"use_friendly_format": False},
                                     {"morning_enabled": False, "evening_enabled": False},
                                     {"morning_enabled": True}]))
        if rnd.random() < 0.3:
            dc.pop("placements")
        else:
            for row in list(dc["placements"]["rows"]):
                wahl = rnd.choice(["raw", "simplified", "symbol", None, "weg", "bleibt"])
                if wahl == "weg":
                    dc["placements"]["rows"].remove(row)
                elif wahl != "bleibt":
                    row["formats"]["email"] = wahl
        _zufall_ampel(rnd, dc)
        if rnd.random() < 0.3:
            dc["preset_name"] = rnd.choice(["wandern", "skitouren", "gibt-es-nicht"])
        if rnd.random() < 0.2:
            dc["metric_alert_levels"] = rnd.choice([{}, {"wind_gust": "off"}])
        if rnd.random() < 0.2:
            dc["alert_preset"] = rnd.choice(["deaktiviert", "standard", ""])
    if rnd.random() < 0.4:
        d["alert_rules"] = [] if rnd.random() < 0.5 else [{**r, "enabled": False} for r in d["alert_rules"]]
    w = rnd.random()  # F020: auch ohne report_config bzw. mit leerem/teilweisem Eintrag
    if w < 0.1:
        d.pop("report_config")
    elif w < 0.15:
        d["report_config"] = {}
    elif w < 0.2:
        d["report_config"].pop("alert_on_changes")
    elif w < 0.55:
        d["report_config"]["alert_on_changes"] = False
    return d


def _zufall_orte(rnd) -> dict:
    d = json.loads(KONFIG_ORTE.read_text(encoding="utf-8"))
    dc = d["display_config"]
    if rnd.random() < 0.6:
        schluessel = ["gust_max_kmh", "precip_sum_mm", "temp_min_c", "temp_max_c", "wind_max_kmh",
                      "uv_index_max", "visibility_min_m", "snow_new_sum_cm", "thunder_level_max", "gust",
                      "freezing_level_m", "snowfall_limit_m", "snow_depth_cm"]
        dc["active_metrics"] = rnd.sample(schluessel, rnd.randint(0, 4))
        if rnd.random() < 0.3:
            dc["active_metrics"].append(rnd.choice([{"metric_id": "gust", "aggregation": "max"},
                                                    {"metric_id": "temperature", "aggregation": "min"},
                                                    {"metric_id": "uv_index", "aggregation": "max"}]))
    _zufall_ampel(rnd, dc)
    if rnd.random() < 0.3:
        d["profil"] = rnd.choice(["wintersport", "Summer_Trekking", "quatsch"])
    return d


def test_f011_aktivierung_und_form_gleich_dem_versandpfad():
    import copy
    import logging
    import random

    sys.path.insert(0, str(ROOT / "src"))
    from app.ampel import resolve_ampel
    from app.loader import load_trip_from_dict
    from services.ampel_alarm import alarmfaehige_felder
    from services.compare_alert import CompareAlertService
    from services.trip_alert import trip_alarmquelle_aktiv

    def produkt_trip(d):
        trip = load_trip_from_dict(copy.deepcopy(d))
        dc = trip.display_config
        # Quelle aus der Produktfunktion; nur der Zusatz „Wetteränderungen an“ steht im
        # Versandpfad inline (src/services/trip_alert.py, check_all_trips).
        quelle = trip_alarmquelle_aktiv(trip) or bool(
            trip.report_config and trip.report_config.alert_on_changes)
        return {f.field for f, _ in alarmfaehige_felder(resolve_ampel(trip), dc, False)} if quelle else set()

    vergleich = CompareAlertService.__new__(CompareAlertService)

    def produkt_orte(d):
        dc = vergleich._display_config_from_active_metrics(d)
        return {f.field for f, _ in alarmfaehige_felder(resolve_ampel(d), dc, True)}

    from services.notification_service import _alert_format_modes

    def produkt_form(d, mid):
        dc = load_trip_from_dict(copy.deepcopy(d)).display_config
        spalte = {"precipitation": "precip", "rain_probability": "pop"}.get(mid, mid)
        modus = _alert_format_modes(dc).get("email", {}).get(spalte)
        return modus == ("symbol" if mid == "thunder" else "simplified")

    pruefer = _modul()
    rnd = random.Random(3625)
    logging.disable(logging.WARNING)
    try:
        for _ in range(300):
            for kontext, zufall, produkt in (("trip", _zufall_trip, produkt_trip),
                                             ("vergleich", _zufall_orte, produkt_orte)):
                d = zufall(rnd)
                soll = produkt(d)
                ist = {f for f, (mid, seite) in _FELD_ZU_LABEL.items()
                       if not pruefer._regel_fehler("x", mid, seite, d, kontext)}
                assert ist == soll, (kontext, json.dumps(d, ensure_ascii=False))
                if kontext == "trip":
                    for mid in ("gust", "wind", "precipitation", "thunder", "temperature", "rain_probability"):
                        assert pruefer._einfach_trip(d, mid) is produkt_form(d, mid), (mid, json.dumps(d))
    finally:
        logging.disable(logging.NOTSET)


# --------------------------------------------------------------------------- F012
def test_f012_handtabelle_gleich_den_produktvorlagen():
    # Paritaet IM TEST (T6: der Prüfer importiert nichts aus src/): jede Vorlage x Metrik.
    sys.path.insert(0, str(ROOT / "src"))
    from app.ampel_templates import AMPEL_TEMPLATES

    pruefer = _modul()
    assert set(pruefer._GRENZEN) == set(AMPEL_TEMPLATES)
    for tid, metriken in pruefer._GRENZEN.items():
        for mid, (unten, oben) in metriken.items():
            e = AMPEL_TEMPLATES[tid]["metrics"][mid]
            assert unten == tuple(e["lower"].get(k) for k in ("red", "orange", "yellow")), (tid, mid)
            assert oben == tuple(e["upper"].get(k) for k in ("yellow", "orange", "red")), (tid, mid)
        assert {"freezing_level", "snowfall_limit"} <= set(metriken), tid  # #3944
        assert {"snow_depth", "temperature_night"} <= set(metriken), tid  # #3945
        for mid in ("temperature", "wind", "gust", "precipitation", "thunder", "visibility",
                    "uv_index", "fresh_snow", "freezing_level", "snowfall_limit", "snow_depth",
                    "temperature_night"):
            ab = pruefer._alarm_ab({"display_config": {"ampel": {"template": tid}}}, mid, "trip")[1]
            assert ab == AMPEL_TEMPLATES[tid]["metrics"][mid]["alarm_ab"], (tid, mid)


# --------------------------------------------------------------------------- F013
@pytest.mark.parametrize("mid,email,telegram,exit_soll", [
    ("gust", "simplified", "raw", 0), ("gust", "raw", "simplified", 1),
    ("precipitation", "raw", "simplified", 0), ("precipitation", "simplified", "raw", 1),
], ids=["boeen_email_einfach", "boeen_nur_telegram_einfach", "niedersch_nur_telegram_einfach",
        "niedersch_email_einfach"])
def test_f013_massgeblich_ist_die_email_zelle(tmp_path, mid, email, telegram, exit_soll):
    def aendern(d):
        row = next(r for r in d["display_config"]["placements"]["rows"] if r["metric_id"] == mid)
        row["formats"] = {"email": email, "telegram": telegram}
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out


def test_f013_leere_tabelle_ist_roh_nicht_altbestand(tmp_path):
    # ``rows: []`` = Tabelle ohne Zeilen -> jede Metrik Roh; fehlende Tabelle = Altbestand (Einfach).
    leer = _konfig_kopie(tmp_path, KONFIG_A, lambda d: d["display_config"]["placements"].update(rows=[]))
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=leer)
    assert lauf.returncode == 1, out
    assert "Böen" in out and "Roh" in out and "Niedersch" not in out, out


def test_f013_wind_hat_zwei_formen(tmp_path):
    # Trip C: Wind Einfach -> Text "mäßig → sehr stark", HTML Ampelpunkt.
    gut, out, _ = _trip(tmp_path, lade(C_DE), konfig=KONFIG_C)
    assert gut.returncode == 0, out
    roh = _konfig_kopie(tmp_path, KONFIG_C, _zeile("wind", "raw"))
    lauf, out2, _ = _trip(tmp_path, lade(C_DE), konfig=roh)
    assert lauf.returncode == 1 and "Wind" in out2 and "Roh" in out2, out2


def test_f013_gewitter_im_orts_vergleich_punkt_und_wort(tmp_path):
    lauf, out, _ = _lauf(tmp_path, lade(ORTE_G), "--konfig", str(KONFIG_ORTE_G), "--kontext", "vergleich")
    assert lauf.returncode == 0, out
    falsch = _verfaelsche(lade(ORTE_G), plain=lambda t: t.replace("15:00 | kein → hoch", "15:00 | 0 → 3", 1))
    lauf2, out2, _ = _lauf(tmp_path, falsch, "--konfig", str(KONFIG_ORTE_G), "--kontext", "vergleich")
    assert lauf2.returncode == 1 and "Gewitter" in out2, out2


_C_ROH = (("gust", {"format_mode": "raw"}), _NIEDERSCH_ROH)  # Altbestand von Trip C: wie die Tabelle


@pytest.mark.parametrize("aendern,exit_soll", [
    (lambda d: None, 0),                                    # Zelle Roh: HTML zeigt Stufenwörter
    (_zeile("thunder", "symbol"), 1), (_zeile("thunder", None), 1),  # sonst Punkt erwartet
    (_ohne_tabelle(*_C_ROH, ("thunder", {"format_mode": "raw"})), 0),
    (_ohne_tabelle(*_C_ROH, ("thunder", {"use_friendly_format": False})), 0),
    (_ohne_tabelle(*_C_ROH), 1),                            # Altbestand ohne Angabe: Punkt
], ids=["zelle_roh", "zelle_symbol", "zeile_fehlt", "altbestand_raw", "altbestand_flag", "altbestand_standard"])
def test_f013_gewitter_html_folgt_der_email_zelle(tmp_path, aendern, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(C_DE), konfig=_konfig_kopie(tmp_path, KONFIG_C, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "HTML: Gewitter: Stundenzeile 15:00 zeigt Einfach (Wort), Soll-Form Einfach (Ampelpunkt)" in out, out


def test_f013_html_wort_neben_ampelpunkt_ist_kein_einfach_punkt(tmp_path):
    falsch = _verfaelsche(lade(DE), html=_boeen_tabelle(lambda t: _spans_zu(t, f"{PUNKT} stark", "09:00")))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "09:00" in out and "Einfach (Wort)" in out, out


# --------------------------------------------------------------------------- F014
def _args(**kw):
    import argparse

    werte = dict(konfig=str(KONFIG_A), eml=None, lang=None, to_contains=None, subject_contains=None,
                 max_age_minutes=None, ignore_mail_age=None)
    return argparse.Namespace(**{**werte, **kw})


@pytest.mark.parametrize("kw,mails,feld,soll", [
    ({"lang": "en"}, [EN, DE], "X-GZ-Lang", "en"),                      # neuere DE-Mail, gesucht EN
    ({}, [EN, DE], "X-GZ-Lang", "de"),                                  # ohne --lang: Deutsch
    ({"to_contains": "golden@"}, [DE, B], "To", "golden@henemm.com"),   # neuere Mail an golden-b@
    ({"subject_contains": "3 Änderungen"}, [DE, C_DE], "Subject", "3 Änderungen"),  # neuere: 8
], ids=["lang", "lang_standard", "to_contains", "subject_contains"])
def test_f014_imap_weg_reicht_die_auswahl_durch(kw, mails, feld, soll):
    _konfig, msg = _modul()._laden(_args(**kw), imap=_Postfach([lade(m) for m in mails]))
    ist = _betreff_klar(msg) if feld == "Subject" else msg[feld]
    assert soll in ist, (feld, ist)


def _betreff_klar(msg) -> str:
    from email.header import decode_header, make_header

    return str(make_header(decode_header(msg["Subject"])))


@pytest.mark.parametrize("max_scan", [50, 1])
def test_f014_postfach_waehlt_die_neueste_mail(max_scan):
    alt, neu = lade(DE), lade(C_DE)
    msg = _modul().fetch_latest_message(imap=_Postfach([alt, neu]), max_scan=max_scan)
    assert "8 Änderungen" in _betreff_klar(msg), _betreff_klar(msg)


# --------------------------------------------------------------------------- F015
@pytest.mark.parametrize("fixture,lang", [(C_DE, "de"), (C_EN, "en")])
def test_f015_alle_ereignisarten_bestehen(tmp_path, fixture, lang):
    lauf, out, _ = _trip(tmp_path, lade(fixture), "--lang", lang, konfig=KONFIG_C)
    assert lauf.returncode == 0, out


# Je Ereignisart eine Verfälschung der Kopfzeilenfarbe (Wert bleibt): Seite, Regel und
# Grenze der Metrik müssen stimmen, sonst wäre das Soll anders.
@pytest.mark.parametrize("alt,neu,label", [
    ("20 km/h → 50 km/h · Segment 2 · stärkste Stunde 14:00: grün → orange",
     "20 km/h → 50 km/h · Segment 2 · stärkste Stunde 14:00: grün → rot", "Wind"),
    ("24,0 °C → 31,0 °C · Segment 2 · stärkste Stunde 13:00: grün → orange",
     "24,0 °C → 31,0 °C · Segment 2 · stärkste Stunde 13:00: grün → rot", "Tageshöchst"),
    ("0 cm → 12 cm · Segment 2 · stärkste Stunde 09:00: grün → orange",
     "0 cm → 12 cm · Segment 2 · stärkste Stunde 09:00: grün → rot", "Neuschnee"),
    ("5.000 m → 150 m · Segment 2 · stärkste Stunde 09:00: grün → orange",
     "5.000 m → 150 m · Segment 2 · stärkste Stunde 09:00: grün → rot", "Sicht"),
    ("3 → 9 · Segment 2 · stärkste Stunde 13:00: grün → orange",
     "3 → 9 · Segment 2 · stärkste Stunde 13:00: grün → rot", "UV-Index"),
    ("(55 km/h → 20 km/h) · Segment 2 · stärkste Stunde 10:00: orange → grün",
     "(55 km/h → 20 km/h) · Segment 2 · stärkste Stunde 10:00: orange → gelb", "Böen"),
], ids=["wind", "tageshoechst", "neuschnee", "sicht", "uv", "entwarnung"])
def test_f015_farbe_je_ereignisart(tmp_path, alt, neu, label):
    falsch = _verfaelsche(lade(C_DE), plain=lambda t: t.replace(alt, neu, 1),
                          html=lambda h: _kopfpaar(h, alt, neu))
    lauf, out, _ = _trip(tmp_path, falsch, konfig=KONFIG_C)
    assert lauf.returncode == 1, out
    assert f"{label}: Kopfzeilen-Ampel" in out, out


# #3954: Gegenstück an der Produktgrenze -- angezeigte 31 °C bzw. UV 9 können roh 30,6 bzw.
# 8,6 sein; mit Puffer 1 ergibt das Produkt dann grün -> gelb (orange erst ab 31 bzw. 9).
@pytest.mark.parametrize("alt,neu,label", [
    ("24,0 °C → 31,0 °C · Segment 2 · stärkste Stunde 13:00: grün → orange",
     "24,0 °C → 31,0 °C · Segment 2 · stärkste Stunde 13:00: grün → gelb", "Tageshöchst"),
    ("3 → 9 · Segment 2 · stärkste Stunde 13:00: grün → orange",
     "3 → 9 · Segment 2 · stärkste Stunde 13:00: grün → gelb", "UV-Index"),
], ids=["tageshoechst", "uv"])
def test_3954_gelb_an_der_produktgrenze_ist_moeglich(tmp_path, alt, neu, label):
    satz_alt, satz_neu = f"{label} von grün auf orange", f"{label} von grün auf gelb"
    falsch = _verfaelsche(
        lade(C_DE), plain=lambda t: t.replace(alt, neu, 1).replace(satz_alt, satz_neu, 1),
        html=lambda h: _kopfpaar(h, alt, neu).replace(satz_alt, satz_neu, 1))
    lauf, out, _ = _trip(tmp_path, falsch, konfig=KONFIG_C)
    assert lauf.returncode == 0, out


def _kopfpaar(h: str, alt: str, neu: str) -> str:
    """Farbpaar der HTML-Kopfzeile, deren Satz mit dem Werte-Teil von ``alt`` beginnt."""
    satz = alt.split(": ")[0].rsplit(" · ", 1)[0]
    paar_alt, paar_neu = alt.rsplit(": ", 1)[1], neu.rsplit(": ", 1)[1]
    m = re.search(re.escape(_html_esc(satz)) + r".*?</td><td align=\"right\"[^>]*>" + re.escape(paar_alt), h, re.S)
    assert m, satz
    return h[:m.start()] + m.group()[:-len(paar_alt)] + paar_neu + h[m.end():]


def _html_esc(text: str) -> str:
    import html

    return html.escape(text, quote=False)


@pytest.mark.parametrize("fixture,lang,konfig,metrik", [
    (C_DE, "de", lambda d: d["display_config"]["metrics"].pop(
        next(i for i, m in enumerate(d["display_config"]["metrics"]) if m["metric_id"] == "wind")), "Wind"),
    (C_DE, "de", _metrik_weg("fresh_snow"), "Neuschnee"),
    (C_DE, "de", _metrik_weg("visibility"), "Sicht"),
    (C_DE, "de", _metrik_weg("thunder"), "Gewitter"),
    (C_DE, "de", _alarm_ab("uv_index", "never"), "UV-Index"),
    (C_EN, "en", _metrik_weg("fresh_snow"), "Fresh snow"),
    (C_EN, "en", _metrik_weg("thunder"), "Thunder"),
    (C_EN, "en", _alarm_ab("gust", "never"), "Gusts"),
], ids=["wind", "neuschnee", "sicht", "gewitter", "uv", "fresh_snow_en", "thunder_en", "entwarnung_en"])
def test_f015_aktivierung_je_ereignisart(tmp_path, fixture, lang, konfig, metrik):
    lauf, out, _ = _trip(tmp_path, lade(fixture), "--lang", lang,
                         konfig=_konfig_kopie(tmp_path, KONFIG_C, konfig))
    assert lauf.returncode == 1, out
    assert f"{metrik}: Ereignis zu" in out, out


@pytest.mark.parametrize("fixture,lang,alt,neu", [
    (C_DE, "de", "Niederschlag weiter rot,", "Niederschlag weiter gelb,"),
    (C_EN, "en", "Precipitation still red,", "Precipitation still yellow,"),
    (C_DE, "de", "Entwarnung Böen: von orange auf grün", "Entwarnung Böen: von orange auf gelb"),
], ids=["sprung_weiter", "sprung_still", "entwarnung_von_auf"])
def test_f015_farbwort_im_satz_bei_sprung_und_entwarnung(tmp_path, fixture, lang, alt, neu):
    falsch = _verfaelsche(lade(fixture), **_beide(lambda t: t.replace(alt, neu)))
    lauf, out, _ = _trip(tmp_path, falsch, "--lang", lang, konfig=KONFIG_C)
    assert lauf.returncode == 1, out
    assert "Farbwörter im Satz" in out, out


@pytest.mark.parametrize("alt,neu", [
    ("Entwarnung Böen: von", "Entwarnung Böen von"),     # ohne Doppelpunkt: Label + Leerzeichen
    ("Entwarnung Böen: von", "Böen: von"),              # ohne Präfix: Label + Doppelpunkt
], ids=["leerzeichen_form", "doppelpunkt_ohne_praefix"])
def test_f015_labelparser_varianten(tmp_path, alt, neu):
    mail = _verfaelsche(lade(C_DE), **_beide(lambda t: t.replace(alt, neu)))
    lauf, out, _ = _trip(tmp_path, mail, konfig=KONFIG_C)
    assert lauf.returncode == 0, out


def test_f015_entwarnung_ohne_bekanntes_label(tmp_path):
    mail = _verfaelsche(lade(C_DE), **_beide(lambda t: t.replace("Entwarnung Böen:", "Entwarnung Hagel:")))
    lauf, out, _ = _trip(tmp_path, mail, konfig=KONFIG_C)
    assert lauf.returncode == 1 and "ohne bekannte Metrik" in out, out


# --------------------------------------------------------------------------- F016
def test_f016_doppelte_uhrzeit(tmp_path):
    falsch = _verfaelsche(lade(DE), html=_boeen_tabelle(lambda t: t.replace(">09:00<", ">08:00<", 1)),
                          plain=lambda t: t.replace("09:00 | stark", "08:00 | stark", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "Böen" in out and "nicht zeitlich aufsteigend" in out, out


def test_f016_ueberschrift_fehlt_trotz_vorher_wert(tmp_path):
    kopf = re.compile(r'<tr><td colspan="2"[^>]*>Stunden \(vorher → jetzt\)</td></tr>')
    falsch = _verfaelsche(lade(DE), html=lambda h: kopf.sub("", h, count=1),
                          plain=lambda t: t.replace("Stunden (vorher → jetzt)\n", "", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "Böen" in out and "fehlt trotz Vorher-Wert" in out, out


def test_f016_gemischte_vorher_zeilen_mit_ueberschrift_bestehen(tmp_path):
    # Überschrift genau dann, wenn MINDESTENS eine Zeile einen Vorher-Wert trägt.
    gemischt = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("0,2 → 1,6", "1,6", 1)))
    lauf, out, _ = _trip(tmp_path, gemischt)
    assert lauf.returncode == 0, out


def test_f016_fuenf_zeilen_mit_luecke_sind_keine_kappung(tmp_path):
    def html(tab):
        tab = re.sub(r'<tr><td [^>]*>15:00</td>.*?</tr>', "", tab, count=1)
        return re.sub(r'<tr><td colspan="2"[^>]*>betroffen 08:00–16:00</td></tr>', "", tab)
    falsch = _verfaelsche(lade(DE), html=_boeen_tabelle(html), plain=lambda t: t.replace(
        "15:00 | stark → sehr stark\nbetroffen 08:00–16:00\n", "", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 0, out


def test_f016_stunden_html_und_text_inhaltlich_gleich(tmp_path):
    # gleiche Zeilenzahl, im Text eine andere Uhrzeit: nur der Abgleich findet es.
    falsch = _verfaelsche(lade(DE), plain=lambda t: t.replace("12:00 | 0,2 → 1,8", "13:00 | 0,2 → 1,8", 1))
    lauf, out, _ = _trip(tmp_path, falsch)
    assert lauf.returncode == 1, out
    assert "HTML und Text weichen ab" in out, out


@pytest.mark.parametrize("fixture,lang,alt,neu,exit_soll", [
    (DE, "de", "3 Änderungen seit dem Briefing", "4 Werte über der Alarm-Schwelle", 1),
    (DE, "de", "3 Änderungen seit dem Briefing", "3 Werte über der Alarm-Schwelle", 0),
    (EN, "en", "3 changes since the briefing", "4 values above the alert threshold", 1),
    (EN, "en", "3 changes since the briefing", "2 values above the alert threshold", 0),
], ids=["de_zu_viele", "de_passt", "en_zu_viele", "en_passt"])
def test_f016_zaehlphrase_werte_ueber_der_schwelle(tmp_path, fixture, lang, alt, neu, exit_soll):
    mail = _verfaelsche(lade(fixture), **_beide(lambda t: t.replace(alt, neu)))
    lauf, out, _ = _trip(tmp_path, mail, "--lang", lang)
    assert lauf.returncode == exit_soll, out


def test_f016_reihenfolge_der_unteren_abo_grenzen(tmp_path):
    # Abo-Abweichung gleich der Vorlage (rot -10, orange -3, gelb 2): Urteil wie ohne Abweichung.
    gleich = _abo("temperature", lower={"red": -10, "orange": -3, "yellow": 2})
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, gleich))
    assert lauf.returncode == 0, out


def test_f016_log_auch_bei_exit_2(tmp_path):
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("{kein json", encoding="utf-8")
    lauf, out, log_dir = _trip(tmp_path, lade(DE), konfig=kaputt)
    assert lauf.returncode == 2, out
    logs = list(log_dir.glob("*_deviation_alert_validation.yaml"))
    assert logs, f"kein Log in {log_dir}"
    log = yaml.safe_load(logs[-1].read_text(encoding="utf-8"))
    assert log["passed"] is False and log["errors"], log


# --------------------------------------------------------------------------- F017
@pytest.mark.parametrize("aendern,exit_soll,metrik", [
    # leere Grundauswahl: Ladepfad setzt den Registerstandard (Böen/Niederschlag/Temperatur an);
    # Form aus der Tabelle (Böen Einfach, Niederschlag Roh) -> Mail A passt.
    (lambda d: d["display_config"].update(metrics=[]), 0, None),
    (lambda d: d["display_config"].pop("metrics"), 0, None),
    # ohne Tabelle: Standard ohne Angabe = Einfach -> Niederschlag Roh in der Mail ist falsch.
    (lambda d: (d["display_config"].update(metrics=[]), d["display_config"].pop("placements")), 1, "Niedersch"),
    # unbekannter format_mode: Produkt fällt auf den Katalog-Standard zurück = Einfach.
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"format_mode": "gibt-es-nicht"})), 0, None),
    (_ohne_tabelle(("precipitation", {"format_mode": "gibt-es-nicht"})), 1, "Niedersch"),
], ids=["metrics_leer", "metrics_fehlt", "metrics_leer_ohne_tabelle", "format_mode_unbekannt_einfach",
        "format_mode_unbekannt_nicht_roh"])
def test_f017_leere_grundauswahl_und_unbekannter_modus(tmp_path, aendern, exit_soll, metrik):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if metrik:
        assert metrik in out and "Böen" not in out, out


@pytest.mark.parametrize("konfig,mid,seite,aktiv,einfach", [
    # Schlüssel display_config fehlt: Modell-Standard (Böen/Wind/Niederschlag/Temperatur an,
    # Gewitter/Sicht aus), Form ohne Tabelle = Einfach.
    ({}, "gust", "oben", True, True), ({}, "thunder", "stufe", False, False),
    ({}, "visibility", "unten", False, False), ({}, "temperature", "unten", True, False),
    # display_config null: Registerstandard (mit Gewitter und Sicht).
    ({"display_config": None}, "thunder", "stufe", True, True),     # Gewitter ohne Tabelle: Punkt
    # ohne display_config: Standard je aggregation.profile
    ({"aggregation": {"profile": "wintersport"}}, "visibility", "unten", True, False),
    ({"aggregation": {"profile": "wintersport"}}, "fresh_snow", "oben", True, False),
    ({"aggregation": {"profile": "wandern"}}, "uv_index", "oben", True, False),
    # #3776: summer_trekking -> alpen-trekking (uv_index aktiv)
    ({"aggregation": {"profile": "summer_trekking"}}, "uv_index", "oben", True, False),
    # nur die Tabelle gespeichert: Standard wie ohne display_config, Form aus der Tabelle
    ({"aggregation": {"profile": "wintersport"}, "display_config": {"placements": {"rows": []}}},
     "visibility", "unten", True, False),
    ({"display_config": {"placements": {"rows": []}}}, "gust", "oben", True, False),
    ({"display_config": None}, "visibility", "unten", True, False),
    ({"display_config": None}, "wind", "oben", True, True),
    ({"display_config": {"metrics": []}}, "uv_index", "oben", False, False),
], ids=["ohne_dc_boeen", "ohne_dc_gewitter", "ohne_dc_sicht", "ohne_dc_tagestief", "dc_null_gewitter",
        "ohne_dc_wintersport_sicht", "ohne_dc_wintersport_neuschnee", "ohne_dc_wandern_uv",
        "ohne_dc_trekking_mit_uv", "nur_tabelle_wintersport", "nur_tabelle_roh",
        "dc_null_sicht", "dc_null_wind", "metrics_leer_uv"])
def test_f017_standard_des_ladepfads(konfig, mid, seite, aktiv, einfach):
    pruefer = _modul()
    assert pruefer._trip_aktiv(konfig, mid, seite) is aktiv
    assert pruefer._einfach_trip(konfig, mid) is einfach


# #3945: fehlt die Nacht in einer eigenen Auswahl, folgt sie der Temperatur; Soll von Hand UND
# gegen den echten Lader. Ohne ``display_config`` (alle Profile): test_3776_grundauswahl_*.
@pytest.mark.parametrize("dc,mid,aktiv", [
    ({"metrics": [{"metric_id": "temperature", "enabled": True}]}, "temperature_night", True),
    ({"metrics": ["temperature"]}, "temperature_night", True),
    ({"metrics": [{"metric_id": "temperature", "enabled": False}]}, "temperature_night", False),
    ({"metrics": [{"metric_id": "wind", "enabled": True}]}, "temperature_night", False),
    ({"metrics": [{"metric_id": "temperature", "enabled": True},
                  {"metric_id": "temperature_night", "enabled": False}]}, "temperature_night", False),
    ({"metrics": [{"metric_id": "temperature", "enabled": False},
                  {"metric_id": "temperature_night", "enabled": True}]}, "temperature_night", True),
    ({"metrics": []}, "temperature_night", False),
    ({"ampel": {"template": "skitouren"}}, "temperature_night", False),
    (None, "temperature_night", False),
    ("fehlt", "snow_depth", True),
    ({"metrics": []}, "snow_depth", False),
], ids=["folgt_temperatur_an", "folgt_temperatur_kurzform", "folgt_temperatur_aus",
        "ohne_temperatur_aus", "nacht_aus_vor_temperatur", "nacht_an_vor_temperatur",
        "liste_leer", "liste_fehlt", "dc_null", "wintersport_ohne_dc_schnee",
        "liste_leer_schnee"])
def test_3945_nacht_und_schneehoehe_an_wie_im_ladepfad(dc, mid, aktiv):
    trip = _gleichlauf_trip("wintersport", "ohne_display_config")
    if dc != "fehlt":
        trip["display_config"] = dc
    seite = {"temperature_night": "beide", "snow_depth": "unten"}[mid]
    assert ((mid, seite) in _lader_aktiv(trip)) is aktiv
    assert _modul()._trip_aktiv(trip, mid, seite) is aktiv


@pytest.mark.parametrize("eintrag,aktiv", [
    ("snow_depth_cm", True), ({"metric_id": "snow_depth", "aggregation": "max"}, True),
    ({"metric_id": "snow_depth", "aggregation": "min"}, False),
    ({"metric_id": "snow_depth", "aggregation": "sum"}, False),
    ({"metric_id": "fresh_snow", "aggregation": "sum"}, False),
], ids=["schluessel", "objekt_max", "objekt_min", "objekt_sum", "neuschnee"])
def test_3945_schneehoehe_im_orts_vergleich_an_wie_im_produkt(eintrag, aktiv):
    # Auswahl als Schluessel oder als Objekt mit Aggregation; Soll von Hand UND gegen das Produkt.
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from app.ampel import resolve_ampel
    from services.ampel_alarm import alarmfaehige_felder
    from services.compare_alert import CompareAlertService

    preset = {"id": "cp", "display_config": {"active_metrics": [eintrag],
                                             "ampel": {"template": "skitouren"}}}
    dc = CompareAlertService._display_config_from_active_metrics(preset)
    felder = {f.field for f, _ in alarmfaehige_felder(resolve_ampel(preset), dc, True)}
    assert ("snow_depth_cm" in felder) is aktiv
    fehler = _modul()._regel_fehler("Schneehöhe", "snow_depth", "unten", preset, "vergleich")
    assert (fehler == []) is aktiv, fehler


# --------------------------------------------------------------------------- Lesen der Mail
def test_text_zeile_mit_paar_ohne_farbwoerter_ist_kein_ereignis(tmp_path):
    # Nur ein Farbpaar ("grün → orange") eröffnet ein Ereignis; eine andere Zeile mit ": a → b"
    # am Ende (hier im Fußteil) bleibt Fließtext.
    mail = _verfaelsche(lade(DE), plain=lambda t: t.replace(
        "Abweichungs-Alarm · Open-Meteo", "Abweichungs-Alarm · Open-Meteo: 1 → 2", 1))
    lauf, out, _ = _trip(tmp_path, mail)
    assert lauf.returncode == 0, out


def test_html_kopfzeile_mit_zeichenreferenz_wird_gelesen(tmp_path):
    # HTML darf Zeichen als Referenz tragen (&#246; = ö); gelesen wird der Klartext.
    mail = _verfaelsche(lade(DE), html=lambda h: h.replace(">Böen von grün", ">B&#246;en von grün", 1))
    lauf, out, _ = _trip(tmp_path, mail)
    assert lauf.returncode == 0, out


# --------------------------------------------------------------------------- F019 / F021 (Hauptlauf)
def _hauptlauf(monkeypatch, mod, log_repo: Path, *args: str):
    """Prüfer über ``main()`` im Testprozess; das Log landet unter ``log_repo`` (nie im
    echten Repo). Rückgabe: Exit-Code."""
    monkeypatch.delenv("GZ_WORKFLOW_LOG_DIR", raising=False)  # #3914: Standardpfad -> log_repo
    monkeypatch.setattr(mod._e2e_paths, "shared_repo_dir", lambda cwd=None: log_repo)
    monkeypatch.setattr(sys, "argv", [str(PRUEFER), *args])
    with pytest.raises(SystemExit) as ende:
        mod.main()
    return ende.value.code


@pytest.mark.parametrize("absender,exit_soll", [
    (None, 0), ("Gregor <angreifer@example.org>", 2),
], ids=["dienst_absender", "fremder_absender"])
def test_f019_postfach_weg_prueft_absender_ohne_naht(monkeypatch, tmp_path, capsys, absender, exit_soll):
    # Echter Postfach-Weg ohne ``vertrauen``-Argument: nur der Postfach-Zugang ist ersetzt, die
    # Vertrauensquelle ist die echte Konfiguration (Dienst-Absender per Umgebung).
    mail = lade(DE) if absender is None else _kopf(lade(DE), "From", absender)
    monkeypatch.setenv("GZ_VALIDATOR_MAIL_FROM", DIENST)
    mod = _modul()
    monkeypatch.setattr(mod, "_open_test_imap", lambda: _Postfach([mail]))
    code = _hauptlauf(monkeypatch, mod, tmp_path, "--konfig", str(KONFIG_A))
    out = capsys.readouterr()
    assert code == exit_soll, out
    if exit_soll:
        assert "ABSENDER" in out.out + out.err and "E2E bestanden" not in out.out, out


def test_f019_ohne_vertrauen_argument_greift_die_konfiguration(monkeypatch):
    monkeypatch.setenv("GZ_VALIDATOR_MAIL_FROM", DIENST)
    mod = _modul()
    fremd = _kopf(lade(DE), "From", "Gregor <angreifer@example.org>")
    monkeypatch.setattr(mod, "_open_test_imap", lambda: _Postfach([fremd]))
    with pytest.raises(ValueError, match="ABSENDER"):
        mod.fetch_latest_message(vertrauen=None)


# --------------------------------------------------------------------------- F021
@pytest.mark.parametrize("aendern,exit_soll", [
    # Abo ``lower: null`` = untere Seite offen: Tagestief immer grün (Mail: grün -> orange)
    (_abo("temperature", lower=None), 1),
    # fehlende rote Grenze unten ist offen, nicht 0: -4 bleibt orange (nicht rot)
    (_abo("temperature", lower={"red": None, "orange": -3, "yellow": 2}), 0),
], ids=["lower_null_seite_offen", "none_grenze_unten_nicht_null"])
def test_f021_abo_untere_seite(tmp_path, aendern, exit_soll):
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aendern))
    assert lauf.returncode == exit_soll, out
    if exit_soll:
        assert "Tagestief" in out, out


@pytest.mark.parametrize("eml,alt,neu,lang", [
    (DE, "Niederschlag von", "Niedersch von", "de"), (EN, "Precipitation worsened", "Precip worsened", "en"),
], ids=["niedersch", "precip"])
def test_f021_altkuerzel_im_label(tmp_path, eml, alt, neu, lang):
    # Kurzform vor #2868 bleibt lesbar (Bestandsmails)
    mail = _verfaelsche(lade(eml), **_beide(lambda t: t.replace(alt, neu)))
    lauf, out, _ = _trip(tmp_path, mail, "--lang", lang)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("eml,exit_soll", [
    (lade(DE), 0), (_verfaelsche(lade(DE), **_beide(lambda t: t.replace("3 Änderungen", "2 Änderungen"))), 1),
], ids=["bestanden", "verletzung"])
def test_f021_log_schreiben_ist_fail_soft(monkeypatch, tmp_path, eml, exit_soll):
    # Log-Ordner nicht anlegbar (Datei im Weg): Prüfergebnis bleibt unverändert
    sperre = tmp_path / "sperre"
    sperre.write_text("keine Ordner", encoding="utf-8")
    pfad = tmp_path / "mail.eml"
    pfad.write_bytes(eml)
    code = _hauptlauf(monkeypatch, _modul(), sperre, "--eml", str(pfad), "--konfig", str(KONFIG_A))
    assert code == exit_soll
    assert not (sperre.parent / ".claude").exists()


# --------------------------------------------------------------------------- #3776 F001
# Gleichlauf der Handkopie ``_TRIP_OHNE_DC`` (ADR-0127 Nr. 5) mit dem echten Lader: Trip ohne
# ``display_config`` (bzw. nur mit ``placements``) und ohne ``weather_config`` -> je Profil und
# alarmrelevantem (Metrik, Seite)-Paar muss ``_trip_aktiv`` dasselbe sagen wie die Grundauswahl,
# die ``app.loader`` einsetzt (Aktivierung laut ``alarmfaehige_felder`` mit jeder Metrik
# alarmfaehig, damit nur die Auswahl zählt). Kein Mock, ohne Netz.
_GLEICHLAUF_PROFILE = ("summer_trekking", "wandern", "wintersport", "allgemein", None, "gibt-es-nicht")
_GLEICHLAUF_FORMEN = ("ohne_display_config", "nur_placements")
_GLEICHLAUF_PAARE = sorted(set(_FELD_ZU_LABEL.values()))


def _gleichlauf_trip(profil, form: str) -> dict:
    trip = {"id": "t3776", "name": "Gleichlauf 3776",
            "stages": [{"id": "T1", "name": "Tag 1", "date": "2026-07-15",
                        "waypoints": [{"id": "G1", "name": "Start", "lat": 47.0, "lon": 11.0,
                                       "elevation_m": 2000}]}]}
    if profil is not None:
        trip["aggregation"] = {"profile": profil}
    if form == "nur_placements":
        trip["display_config"] = {"placements": {"rows": [{"metric_id": "wind",
                                                           "places": {"email": True}}]}}
    return trip


def _lader_aktiv(trip: dict) -> set:
    """(Metrik, Seite)-Paare, die der echte Lader ohne eigene Liste aktiv setzt."""
    import copy
    import logging

    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from app.loader import load_trip_from_dict
    from services.ampel_alarm import AMPEL_FELDER, alarmfaehige_felder

    logging.disable(logging.WARNING)
    try:
        dc = load_trip_from_dict(copy.deepcopy(trip)).display_config
    finally:
        logging.disable(logging.NOTSET)
    alle_an = {"metrics": {f.catalog_id: {"alarm_ab": "orange"} for f in AMPEL_FELDER}}
    return {_FELD_ZU_LABEL[f.field] for f, _ in alarmfaehige_felder(alle_an, dc, False)}


def _gleichlauf_abweichung(pruefer, profil, form: str, mid: str, seite: str):
    """None bei Gleichlauf, sonst Beschreibung der Abweichung (auch fuer Mutations-Nachweis)."""
    trip = _gleichlauf_trip(profil, form)
    lader = (mid, seite) in _lader_aktiv(trip)
    pruef = pruefer._trip_aktiv(trip, mid, seite)
    if lader == pruef:
        return None
    return f"{profil}/{form}/{mid}:{seite}: Lader={lader} Prüfer={pruef}"


def _gleichlauf_abweichungen(pruefer) -> list:
    return [a for p in _GLEICHLAUF_PROFILE for f in _GLEICHLAUF_FORMEN
            for mid, seite in _GLEICHLAUF_PAARE
            if (a := _gleichlauf_abweichung(pruefer, p, f, mid, seite))]


def test_3776_gleichlauf_paare_decken_trip_aktiv_ab():
    """Jedes Paar, das der Prüfer auswertet, steht im Gleichlauf (neues Paar -> rot)."""
    assert set(_GLEICHLAUF_PAARE) == set(_modul()._TRIP_AKTIV)


def test_3776_gleichlauf_profile_decken_handkopie_und_produkt_ab():
    """Jedes Profil der Handkopie und jedes ``ActivityProfile`` wird geprüft."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from app.profile import ActivityProfile

    profile = set(_GLEICHLAUF_PROFILE)
    assert set(_modul()._TRIP_OHNE_DC) <= profile
    assert {p.value for p in ActivityProfile} <= profile


@pytest.mark.parametrize("mid,seite", _GLEICHLAUF_PAARE, ids=[f"{m}-{s}" for m, s in _GLEICHLAUF_PAARE])
@pytest.mark.parametrize("form", _GLEICHLAUF_FORMEN)
@pytest.mark.parametrize("profil", _GLEICHLAUF_PROFILE, ids=lambda p: str(p))
def test_3776_grundauswahl_ohne_display_config_wie_lader(profil, form, mid, seite):
    """GIVEN Trip ohne display_config/weather_config (Profil X) WHEN der Prüfer die
    Aktivierung von (Metrik, Seite) bestimmt THEN dasselbe wie der echte Lader."""
    assert _gleichlauf_abweichung(_modul(), profil, form, mid, seite) is None
