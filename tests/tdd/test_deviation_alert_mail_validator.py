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
