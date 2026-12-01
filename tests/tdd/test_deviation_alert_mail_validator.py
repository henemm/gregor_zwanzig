"""TDD RED -- Prüfer für den Abweichungs-Alarm (Mail) gegen die Einstellung (#3625, Epic #3585).

Spec: docs/specs/modules/feat_3585_s1_deviation_alert_validator.md (AC-1..AC-11, Test 1-11).

Eingabe ist echte Renderer-Ausgabe: ``tests/fixtures/mail/deviation_alert_*.eml`` entstehen
aus dem Versandpfad (Loader -> ``ampel_alarm._ereignis`` -> ``to_alert_message`` bzw.
``to_multi_point_alert_message`` mit ``_alert_format_modes``/``_alert_indicator_keys`` ->
``render_channel_texts`` -> ``build_mime_message``), daneben die Konfiguration, aus der sie
entstanden (``*.konfig.json``, Persistenzformat). Trip A: Böen Einfach, Niederschlag und
Temperatur Roh, Vorlage alpen-trekking; Trip B: Böen Roh, Niederschlag Einfach; Orte:
Vorlage allgemein. Verfälschungen per String-Ersetzung auf der echten Mail; der Prüfer läuft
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


@pytest.mark.parametrize("alt,neu,exit_soll", [
    ("→ 57 km/h", "→ 50 km/h", 0),   # oben genau auf der Grenze orange (>=)
    ("→ 57 km/h", "→ 49 km/h", 1),   # knapp darunter: Soll gelb
    ("32 km/h →", "34 km/h →", 0),   # von-Wert knapp unter gelb: grün bleibt richtig
    ("32 km/h →", "35 km/h →", 1),   # von-Wert genau auf gelb: grün ist falsch
    ("→ −4,0 °C", "→ −3,1 °C", 0),   # unten knapp unter -3: orange (<)
    ("→ −4,0 °C", "→ −3,0 °C", 1),   # unten genau auf -3: nicht orange, Soll gelb
])
def test_ac3_grenzwerte_der_handtabelle(tmp_path, alt, neu, exit_soll):
    lauf, out, _ = _trip(tmp_path, _verfaelsche(lade(DE), **_beide(lambda t: t.replace(alt, neu))))
    assert lauf.returncode == exit_soll, out


# --------------------------------------------------------------------------- AC-4
def test_ac4_ereignis_ohne_aktive_regel_trip(tmp_path):
    def aus(d):
        next(r for r in d["alert_rules"] if r["metric"] == "precipitation_sum")["enabled"] = False
    lauf, out, _ = _trip(tmp_path, lade(DE), konfig=_konfig_kopie(tmp_path, KONFIG_A, aus))
    assert lauf.returncode == 1, out
    assert _nennt(out, "Niedersch", "precipitation"), out
    gegen, out2, _ = _trip(tmp_path, lade(DE))
    assert gegen.returncode == 0, out2


def test_ac4_ereignis_ohne_aktive_stufe_orte(tmp_path):
    def aus(d):
        d["display_config"]["metric_alert_levels"]["precipitation_sum"] = "off"
    konfig = _konfig_kopie(tmp_path, KONFIG_ORTE, aus)
    lauf, out, _ = _lauf(tmp_path, lade(ORTE), "--konfig", str(konfig), "--kontext", "vergleich")
    assert lauf.returncode == 1, out
    assert _nennt(out, "Niedersch", "precipitation"), out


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


def test_ac7_keine_mail_ist_kein_bestehen(tmp_path):
    assert PRUEFER.exists(), "Prüfer fehlt (#3625)"
    lauf = subprocess.run([sys.executable, str(PRUEFER), "--eml", str(tmp_path / "fehlt.eml"),
                           "--konfig", str(KONFIG_A)], capture_output=True, text=True,
                          cwd=str(tmp_path), timeout=120,
                          env={**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "test-3625"})
    assert lauf.returncode != 0 and "E2E bestanden" not in lauf.stdout, lauf.stdout + lauf.stderr
    with pytest.raises(ValueError):
        _modul().fetch_latest_message(imap=_Postfach([]))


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


_TAGESTIEF_TEXT = ("Tagestief von grün auf orange gestiegen: 5,0 °C → −4,0 °C · Segment 2 · "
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
        "Böen von grün auf orange gestiegen", "Gewitter stärker")))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _regel_dazu("thunder_level"))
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
    # Gewitter (#3515): HTML immer Ampelpunkt, Text immer Stufenwort -- auch bei Roh-Tabelle.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _regel_dazu("thunder_level"))
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("teil", ["html", "plain"])
def test_f002_gewitter_mit_zahl_scheitert(tmp_path, teil):
    ersetzen = {"html": _boeen_tabelle(lambda t: _spans_zu(t, _ZAHLEN, "08:00")),
                "plain": lambda t: t.replace("08:00 | stark → sehr stark", "08:00 | 31 → 52", 1)}
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    mail = _verfaelsche(mail, **{teil: ersetzen[teil]})
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _regel_dazu("thunder_level"))
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == 1, out
    assert "Gewitter" in out and "08:00" in out, out


def test_f002_gewitter_text_mit_punkt_statt_wort_ist_kein_bestehen(tmp_path):
    # Text-Teil kennt keinen Punkt: das Stufenwort ist Pflicht, eine Zahl dort ist falsch.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace("Böen von grün", "Gewitter von grün")))
    mail = _verfaelsche(mail, plain=lambda t: t.replace("15:00 | stark → sehr stark", "15:00 | 3 → 4", 1))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _regel_dazu("thunder_level"))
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
    (_ohne_tabelle(_NIEDERSCH_ROH, ("gust", {"enabled": False, "morning_enabled": True})), 0, None),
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


def test_f008_uv_index_braucht_keine_alarmregel(tmp_path):
    # alpen-trekking UV oben 6/8/10: 2,2 grün, 7,6 gelb; UV hat keine Alarmregel (nur Ampel).
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "Niedersch von gelb auf orange", "UV-Index von grün auf gelb").replace("gelb → orange", "grün → gelb")))
    lauf, out, _ = _trip(tmp_path, mail)
    assert lauf.returncode == 0, out


@pytest.mark.parametrize("regel,exit_soll", [(True, 0), (False, 1)], ids=["mit_regel", "ohne_regel"])
def test_f008_sicht_braucht_regel_visibility(tmp_path, regel, exit_soll):
    # alpen-trekking Sicht unten 100/300/1000: 2,2 und 7,6 rot.
    mail = _verfaelsche(lade(DE), **_beide(lambda t: t.replace(
        "Niedersch von gelb auf orange gestiegen", "Sicht von rot auf rot gesunken").replace(
        "gelb → orange", "rot → rot")))
    konfig = _konfig_kopie(tmp_path, KONFIG_A, _regel_dazu("visibility") if regel else lambda d: None)
    lauf, out, _ = _trip(tmp_path, mail, konfig=konfig)
    assert lauf.returncode == exit_soll, out
    if not regel:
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
