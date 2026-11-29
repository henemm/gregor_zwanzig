"""#3260 Schritt 1, Scheibe D2: der Orte-Validator prueft die Ampelfarbe.

SPEC: docs/specs/modules/feat_3260_s1d2_validator_ampelfarbe.md (AC-1 .. AC-11),
ADR-0106 (Abo-Ampel), ADR-0127 (keine neuen Produktimporte im Pruefcode).

Kern-Schicht, ohne Netz, ohne ``Mock()``/``patch()``: die Orte-Mails entstehen
in-process ueber den echten Versandweg (``sende_orte_mail`` ->
``send_one_compare_preset``, Wetter aus ``vergleichs_mail_fixture``), werden
mit ``build_mime_message`` zur echten multipart/alternative-Mail und vom ECHTEN
``email_spec_validator.validate_message`` mit dem Soll aus der gespeicherten
Konfiguration (wie ``--konfig``) geprueft. Gegenproben entstehen durch gezielte
Aenderung genau einer Zelle (Punktfarbe bzw. Zell-Toenung). Die Rohwerte
(``--ampel-werte``) stammen aus denselben Fixture-Datenpunkten, aus denen die
Mail gerendert wird -- nicht aus der Mail.

Gate-Log (#3503): die In-Process-Tests rufen nur ``validate_message`` auf (das
Log schreibt allein ``main()``); die CLI-Laeufe (AC-4) laufen ueber
``validator_lauf`` aus einer Hook-Kopie mit Log in ``tmp_path``.

Erwartete Schnittstellen (laut Spec/Analyse)
--------------------------------------------
* ``email_spec_validator.validate_message(..., ampel_werte=<dict>)`` und CLI
  ``--ampel-werte <JSON>`` (Exit 2 bei ungueltiger Angabe oder ohne ``--konfig``,
  Meldung nennt ``--ampel-werte``).
* Rohwert-Schema Orte: ``roh[<Metrik-ID>]["uebersicht"][<Ort-Nr> - 1]`` (Tageswert
  der Vergleichstabelle) und ``roh[<Metrik-ID>]["<Ort-Nr>"][<j>]`` (Rohwert der
  j-ten Stundenzeile des Orts-Stundenverlaufs, wie beim Trip eine Liste je
  Stunde); Ort-Nr beginnt bei 1 (Folge ``location_ids``).
* Meldungen: ``SOLL: Ampelfarbe Vergleichstabelle (HTML) '<Zeile>' Ort <n>: <ist>
  statt <soll>``; Stundenverlauf mit Ort (Name oder ``Ort <n>``), Spalte in
  Hochkommata und Stunde; Ampelpunkt ohne Vergleichswert:
  ``... Farbe nicht pruefbar``.
* ``briefing_mail_validator.ampel_werte_parsen`` bleibt in Signatur, Ergebnis und
  Fehlertexten unveraendert (AC-5).
* ``staging_mail_pruefen._bereite_compare(api, tag, angelegt, orte_anzahl,
  konfig=True)`` setzt per Read-Modify-Write die Roh-Form fuer ``email`` und
  ``hourly`` und schreibt ueber ``PUT /api/briefings/<id>/placements?kind=vergleich``.
* ``_soll_aus_konfiguration.AMPEL_AUSNAHMEN`` (AC-11): benannte Renderer-
  Abweichungen bei der Farbe, ``dict`` Name -> ``{"stelle", "metrik", "issue", ...}``,
  Anzahl <= ``HOECHSTSTAND_AMPEL_AUSNAHMEN`` (darf nur sinken).
"""
from __future__ import annotations

import copy
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from output.metric_format import _AMPEL_DOT_COLORS
from output.renderers.email.design_tokens import _TONE_CSS
from tests.helpers.einstellung_gleich_mail_orte import (
    ORTE, _ergebnis_je_ort, preset_dict, profil_anlegen, sende_orte_mail,
)
from tests.helpers.mail_lang_fixture import validator_lauf
from tests.tdd.test_validator_genau_eine_form import _msg, _text, orte_preset

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
WERKZEUG = ROOT / ".claude" / "tools" / "staging_mail_pruefen.py"

#: Groessen mit Ampelpunkt in der Einfach-Form (Orte-Uebersicht und -Stundenverlauf).
AMPEL4 = ("wind", "gust", "precipitation", "rain_probability")
#: Ohne Gewitter (eigene Stufenlogik ohne Zahl, nicht Teil dieser Scheibe) und
#: ohne Sonnenstunden; Bewoelkung (Symbol) und Windrichtung bleiben drin.
METRIKEN = ("temperature", "wind", "gust", "precipitation", "rain_probability",
            "cloud_total", "wind_direction")
UEBERSICHT_LABEL = {"wind": "Wind", "gust": "Böen", "precipitation": "Niederschlag",
                    "rain_probability": "Regenwahrscheinlichkeit"}
STUNDEN_SPALTE = {"wind": "Wind", "gust": "Gust", "precipitation": "Rain",
                  "rain_probability": "Rain%"}
#: Ampel-Groesse -> Feld des Datenpunkts (Stundenwert).
FELD_STUNDE = {"wind": "wind10m_kmh", "gust": "gust_kmh", "precipitation": "precip_1h_mm",
               "rain_probability": "pop_pct"}
ORTSNAMEN = {k: v[0] for k, v in ORTE.items()}
#: Fuellfarbe des Ampelpunkts je Stufe (Renderer-Palette, nur zum Verfaelschen).
PUNKT = {stufe: fill for stufe, (fill, _ring) in _AMPEL_DOT_COLORS.items()}
#: AC-6: Abo-Ampel mit Windgrenzen 20/25/60 und markierten Sektoren S/SW
#: (Grenzen 10/15/22) -- die Wind-Zelle mit Kompass wird angehoben.
AMPEL_RICHTUNG = {"template": "allgemein", "metrics": {
    "wind": {"upper": {"yellow": 20, "orange": 25, "red": 60}},
    "wind_direction": {"enabled": True, "modus": "sektoren", "sektoren": ["S", "SW"],
                       "upper": {"yellow": 10, "orange": 15, "red": 22}}}}
#: AC-9: Nutzer B mit eigener Abo-Ampel (Windgrenzen 20/25/60).
AMPEL_B = {"template": "allgemein", "metrics": {
    "wind": {"upper": {"yellow": 20, "orange": 25, "red": 60}}}}
#: AC-11: Hoechststand benannter Farb-Ausnahmen bei Einfuehrung -- darf nur sinken.
HOECHSTSTAND_AMPEL_AUSNAHMEN = 0


def _lade(pfad: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(pfad))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def soll():
    return _lade(HOOKS / "_soll_aus_konfiguration.py", "_soll_aus_konfiguration_d2")


@pytest.fixture(scope="module")
def esv():
    return _lade(HOOKS / "email_spec_validator.py", "email_spec_validator_d2")


@pytest.fixture(scope="module")
def bmv():
    return _lade(HOOKS / "briefing_mail_validator.py", "briefing_mail_validator_d2")


# --------------------------------------------------------------------------- #
# Mails (echter Versandweg) und Rohwerte (aus denselben Fixture-Datenpunkten)
# --------------------------------------------------------------------------- #
_CACHE: dict = {}


def orte_mail(fmt: str, *, ampel: dict | None = None, lang: str = "de",
              uid: str | None = None) -> dict:
    schluessel = (fmt, json.dumps(ampel, sort_keys=True), lang, uid)
    if schluessel not in _CACHE:
        p = orte_preset(fmt, metriken=METRIKEN)
        if ampel is not None:
            p["display_config"]["ampel"] = copy.deepcopy(ampel)
        m = sende_orte_mail(p, uid=uid, language=None if lang == "de" else lang)
        _CACHE[schluessel] = {"html": m.html, "plain": m.plain, "subject": m.subject,
                              "lang": lang, "uid": m.uid,
                              "konfig": {"preset": m.roh, "orte": dict(ORTSNAMEN)}}
    return _CACHE[schluessel]


def _tageswert(mid: str, loc) -> float:
    """Tageswert der Vergleichstabelle aus der Fixture (Engine-Feld bzw. Summe/
    Maximum der Stunden, wie die Ergebnisse ``build_result`` gebaut sind)."""
    if mid == "wind":
        return loc.wind_max
    if mid == "gust":
        return loc.gust_max
    werte = [getattr(dp, FELD_STUNDE[mid]) for dp in loc.hourly_data]
    return round(sum(werte), 3) if mid == "precipitation" else max(werte)


def rohwerte(groessen=AMPEL4) -> dict:
    """``--ampel-werte`` der Orte-Mail: Tageswert je Ort (``uebersicht``) und
    Stundenwert je Ort-Nr und Stundenzeile, aus den Fixture-Datenpunkten."""
    ids = preset_dict("basis")["location_ids"]
    je_ort = _ergebnis_je_ort()
    roh = {}
    for mid in groessen:
        eintrag = {"uebersicht": [_tageswert(mid, je_ort[lid]) for lid in ids]}
        for nr, lid in enumerate(ids, start=1):
            eintrag[str(nr)] = [getattr(dp, FELD_STUNDE[mid]) for dp in je_ort[lid].hourly_data]
        roh[mid] = eintrag
    return roh


def pruefe(esv, mail: dict, *, html: str | None = None, konfig: dict | None = None,
           ampel_werte: dict | None = None) -> tuple[bool, list[str]]:
    """Echter Validator an der echten Mail; ``ampel_werte`` wie ``--ampel-werte``."""
    kw = {}
    if ampel_werte is not None:
        if "ampel_werte" not in inspect.signature(esv.validate_message).parameters:
            pytest.fail("email_spec_validator.validate_message nimmt keine Rohwerte an "
                        "(ampel_werte / --ampel-werte fehlt)")
        kw["ampel_werte"] = copy.deepcopy(ampel_werte)
    msg = _msg(mail["subject"], html if html is not None else mail["html"], mail["plain"],
               "compare", lang=mail["lang"])
    return esv.validate_message(msg, konfig=copy.deepcopy(konfig or mail["konfig"]), **kw)


def farbmeldungen(fehler: list[str]) -> list[str]:
    return [f for f in fehler if "Ampelfarbe" in f or "Farbe nicht pruefbar" in f]


def nennt_ort(meldung: str, nr: int, name: str) -> bool:
    return name in meldung or re.search(rf"\bOrt {nr}\b", meldung) is not None


# --------------------------------------------------------------------------- #
# Gezielte Aenderung genau einer Zelle (Inhalt und/oder Toenung)
# --------------------------------------------------------------------------- #
_TABLE = re.compile(r"<table\b.*?</table>", re.S)
_PUNKT_RE = re.compile(r"(border-radius:\s*50%;\s*background:\s*)(#[0-9a-fA-F]{6})")


def _koepfe(block: str) -> list[str]:
    return [_text(k) for k in re.findall(r"<th\b[^>]*>(.*?)</th>", block, re.S)]


def _zeit_tabellen(html: str) -> list[str]:
    return [m.group(0) for m in _TABLE.finditer(html) if (k := _koepfe(m.group(0))) and k[0] == "Zeit"]


def _zelle_ersetzen(html: str, block: str, reihe, index: int, fn) -> str:
    zellen = list(re.finditer(r"<t([hd])\b([^>]*)>(.*?)</t[hd]>", reihe.group(0), re.S))
    z = zellen[index]
    attrs, inhalt = fn(z.group(2), z.group(3))
    neu = f"<t{z.group(1)}{attrs}>{inhalt}</t{z.group(1)}>"
    neue_reihe = reihe.group(0)[:z.start()] + neu + reihe.group(0)[z.end():]
    assert neue_reihe != reihe.group(0), "Testaufbau: Aenderung trifft die Zelle nicht"
    return html.replace(block, block[:reihe.start()] + neue_reihe + block[reihe.end():])


def _stunden_reihe(html: str, ort_nr: int, zeile: int, spalte: str):
    tabellen = _zeit_tabellen(html)
    assert len(tabellen) >= ort_nr, f"Testaufbau: kein Stundenverlauf fuer Ort {ort_nr}"
    block = tabellen[ort_nr - 1]
    kopf = _koepfe(block)
    assert spalte in kopf, f"Testaufbau: Spalte {spalte!r} fehlt in {kopf}"
    reihen = [r for r in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", block, re.S) if "<td" in r.group(1)]
    return block, reihen[zeile], kopf.index(spalte)


def stundenzelle(html: str, ort_nr: int, zeile: int, spalte: str) -> tuple[str, str]:
    _b, reihe, i = _stunden_reihe(html, ort_nr, zeile, spalte)
    z = re.findall(r"<td\b([^>]*)>(.*?)</td>", reihe.group(0), re.S)[i]
    return z[0], z[1]


def aendere_stundenzelle(html: str, ort_nr: int, zeile: int, spalte: str, fn) -> str:
    block, reihe, i = _stunden_reihe(html, ort_nr, zeile, spalte)
    return _zelle_ersetzen(html, block, reihe, i, fn)


def _uebersicht_reihe(html: str, label: str):
    for m in _TABLE.finditer(html):
        block = m.group(0)
        if (_koepfe(block) or [""])[0] != "Metrik":
            continue
        for r in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", block, re.S):
            zellen = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", r.group(0), re.S)
            if zellen and _text(zellen[0]) == label:
                return block, r
    raise AssertionError(f"Testaufbau: Zeile {label!r} fehlt in der Vergleichstabelle")


def uebersichtszelle(html: str, label: str, ort_nr: int) -> tuple[str, str]:
    _b, r = _uebersicht_reihe(html, label)
    return re.findall(r"<t[hd]\b([^>]*)>(.*?)</t[hd]>", r.group(0), re.S)[ort_nr]


def aendere_uebersichtszelle(html: str, label: str, ort_nr: int, fn) -> str:
    block, r = _uebersicht_reihe(html, label)
    return _zelle_ersetzen(html, block, r, ort_nr, fn)


def punktstufe(inhalt: str) -> str:
    treffer = _PUNKT_RE.search(inhalt)
    assert treffer, f"Testaufbau: kein Ampelpunkt in {inhalt!r}"
    return next(s for s, f in PUNKT.items() if f.lower() == treffer.group(2).lower())


def andere_stufe(stufe: str) -> str:
    return "red" if stufe != "red" else "green"


def punkt_auf(stufe: str):
    return lambda attrs, inhalt: (attrs, _PUNKT_RE.sub(lambda t: t.group(1) + PUNKT[stufe], inhalt, count=1))


def toenung_auf(farbe: str):
    return lambda attrs, inhalt: (re.sub(r"background:\s*[^;\"]+", f"background:{farbe}", attrs, count=1),
                                  inhalt)


def toenung(attrs: str) -> str:
    """Stufe der Zell-Toenung (transparent/ohne = gruen)."""
    treffer = re.search(r"background:\s*(#[0-9a-fA-F]{6})", attrs)
    farbe = treffer.group(1).lower() if treffer else ""
    return next((k for k, (bg, _fg) in _TONE_CSS.items() if k != "green" and bg.lower() == farbe), "green")


# =========================================================================== #
# AC-1: Ampelpunkt der Orte-Uebersicht (Einfach) -- Farbe wird geprueft
# =========================================================================== #
def test_ac1_unveraenderte_einfach_mail_mit_rohwerten_ohne_farbbefund(esv):
    """GIVEN die echte Orte-Mail Einfach (Ampelpunkte in Uebersicht und
    Stundenverlauf) und passende Rohwerte
    WHEN der Validator mit --konfig und --ampel-werte prueft
    THEN besteht sie ohne jede Farb-Meldung (Gegenprobe zu AC-1)."""
    ok, fehler = pruefe(esv, orte_mail("simplified"), ampel_werte=rohwerte())
    assert ok and not farbmeldungen(fehler), fehler


@pytest.mark.parametrize("mid", AMPEL4)
def test_ac1_falsche_punktfarbe_in_der_uebersicht_macht_validator_rot(esv, mid):
    """GIVEN die echte Orte-Mail Einfach mit Ampelpunkt in der Uebersichtszeile
    WHEN der Punkt von Ort 2 (Sulden) eine andere Stufenfarbe zeigt als die
    Abo-Ampel fuer den Rohwert verlangt
    THEN meldet der Validator einen Fehler mit Zeile, Ort und Soll-Stufe
    (heute: reiner Ampelpunkt wird still uebersprungen -> gruen)."""
    mail, label = orte_mail("simplified"), UEBERSICHT_LABEL[mid]
    _attrs, inhalt = uebersichtszelle(mail["html"], label, 2)
    richtig = punktstufe(inhalt)
    falsch = aendere_uebersichtszelle(mail["html"], label, 2, punkt_auf(andere_stufe(richtig)))
    ok, fehler = pruefe(esv, mail, html=falsch, ampel_werte=rohwerte())
    treffer = [f for f in fehler if "Ampelfarbe Vergleichstabelle" in f and f"'{label}'" in f
               and nennt_ort(f, 2, "Sulden")]
    assert not ok and treffer, f"falsche Punktfarbe ({label}, Sulden) besteht: {fehler}"
    assert any(f"statt {richtig}" in t for t in treffer), f"Soll-Stufe {richtig} fehlt: {treffer}"


# =========================================================================== #
# AC-2: Ampelpunkt im Orte-Stundenverlauf (HTML)
# =========================================================================== #
@pytest.mark.parametrize("mid", AMPEL4)
def test_ac2_falsche_punktfarbe_im_stundenverlauf_macht_validator_rot(esv, mid):
    """GIVEN der Orte-Stundenverlauf (HTML) der echten Einfach-Mail
    WHEN der Ampelpunkt in Sulden 10:00 (Spalte der Groesse) die falsche
    Stufenfarbe zeigt
    THEN meldet der Validator einen Fehler mit Ort, Spalte und Stunde
    (heute: Farbe im Stundenverlauf ungeprueft -> gruen)."""
    mail, spalte = orte_mail("simplified"), STUNDEN_SPALTE[mid]
    _attrs, inhalt = stundenzelle(mail["html"], 2, 2, spalte)
    falsch = aendere_stundenzelle(mail["html"], 2, 2, spalte, punkt_auf(andere_stufe(punktstufe(inhalt))))
    ok, fehler = pruefe(esv, mail, html=falsch, ampel_werte=rohwerte())
    treffer = [f for f in fehler if "Ampelfarbe" in f and "Stundenverlauf" in f and f"'{spalte}'" in f
               and nennt_ort(f, 2, "Sulden") and re.search(r"\b10(:00)?\b", f)]
    assert not ok and treffer, f"falsche Punktfarbe Stundenverlauf {spalte} besteht: {fehler}"


def test_ac2_je_ort_und_spalte_nur_die_erste_abweichung(esv):
    """GIVEN zwei falsche Gust-Punkte in Sulden (10:00, 11:00) und einer in
    Kronplatz (10:00)
    WHEN der Validator prueft
    THEN steht je Ort genau eine Gust-Meldung (erste Abweichung je Ort x Spalte)."""
    mail = orte_mail("simplified")
    html = mail["html"]
    for ort_nr, zeile in ((2, 2), (2, 3), (1, 2)):
        _a, inhalt = stundenzelle(html, ort_nr, zeile, "Gust")
        html = aendere_stundenzelle(html, ort_nr, zeile, "Gust", punkt_auf(andere_stufe(punktstufe(inhalt))))
    _ok, fehler = pruefe(esv, mail, html=html, ampel_werte=rohwerte())
    gust = [f for f in fehler if "Ampelfarbe" in f and "Stundenverlauf" in f and "'Gust'" in f]
    sulden = [f for f in gust if nennt_ort(f, 2, "Sulden")]
    kronplatz = [f for f in gust if nennt_ort(f, 1, "Kronplatz")]
    assert len(sulden) == 1 and len(kronplatz) == 1, f"erwartet je Ort genau eine Meldung: {gust}"


# =========================================================================== #
# AC-3: Ampelpunkt ohne Zahl und ohne Rohwert -> "Farbe nicht pruefbar"
# =========================================================================== #
def test_ac3_ampelpunkt_ohne_rohwert_ist_befund_nie_stilles_bestehen(esv):
    """GIVEN die echte Einfach-Mail (Ampelpunkte ohne Zahl) und KEINE Rohwerte
    WHEN der Validator mit --konfig laeuft
    THEN besteht er nicht und meldet "Farbe nicht pruefbar" fuer jede
    Ampel-Zeile der Uebersicht und jede Ampel-Spalte des Stundenverlaufs."""
    ok, fehler = pruefe(esv, orte_mail("simplified"))
    befunde = [f for f in fehler if "Farbe nicht pruefbar" in f]
    assert not ok and befunde, f"Ampelpunkte ohne Vergleichswert bestehen still: {fehler}"
    fehlend = [UEBERSICHT_LABEL[m] for m in AMPEL4
               if not any("Vergleichstabelle" in f and f"'{UEBERSICHT_LABEL[m]}'" in f for f in befunde)]
    fehlend += [STUNDEN_SPALTE[m] for m in AMPEL4
                if not any("Stundenverlauf" in f and f"'{STUNDEN_SPALTE[m]}'" in f for f in befunde)]
    assert not fehlend, f"ohne Befund 'Farbe nicht pruefbar': {fehlend}; Befunde: {befunde}"


def test_ac3_mit_passenden_rohwerten_verschwindet_der_befund(esv):
    """GIVEN dieselbe Einfach-Mail und passende Rohwerte fuer alle Ampel-Groessen
    WHEN der Validator laeuft
    THEN gibt es keinen Befund "Farbe nicht pruefbar" (auch nicht fuer das
    Bewoelkungs-Symbol, das kein Vergleichswert ist)."""
    _ok, fehler = pruefe(esv, orte_mail("simplified"), ampel_werte=rohwerte())
    assert not [f for f in fehler if "Farbe nicht pruefbar" in f], fehler


def test_ac3_fehlt_eine_groesse_in_den_rohwerten_nur_dort_befund(esv):
    """GIVEN Rohwerte ohne Boeen
    WHEN der Validator die Einfach-Mail prueft
    THEN betrifft "Farbe nicht pruefbar" nur Boeen (Uebersicht 'Böen',
    Stundenverlauf 'Gust'), keine andere Groesse."""
    roh = rohwerte()
    del roh["gust"]
    _ok, fehler = pruefe(esv, orte_mail("simplified"), ampel_werte=roh)
    befunde = [f for f in fehler if "Farbe nicht pruefbar" in f]
    assert befunde and all("'Böen'" in f or "'Gust'" in f for f in befunde), befunde


# =========================================================================== #
# AC-4: CLI --ampel-werte -- frueh pruefen, Exit 2
# =========================================================================== #
def _eml_und_konfig(tmp_path: Path, fmt: str = "simplified") -> tuple[bytes, str]:
    mail = orte_mail(fmt)
    eml = _msg(mail["subject"], mail["html"], mail["plain"], "compare").as_bytes()
    konfig = tmp_path / "konfig.json"
    konfig.write_text(json.dumps(mail["konfig"]), encoding="utf-8")
    return eml, str(konfig)


_KAPUTT = {
    "kein-json": "das ist kein JSON",
    "unbekannte-groesse": json.dumps({"foehn": {"uebersicht": [1, 2, 3]}}),
    "wert-keine-zahl": json.dumps({"wind": {"uebersicht": ["viel", 1, 2]}}),
    "ort-nr-ausserhalb": json.dumps({"wind": {"0": [1.0]}}),
    "ort-nr-nicht-numerisch": json.dumps({"wind": {"x": [1.0]}}),
}


@pytest.mark.parametrize("fall", sorted(_KAPUTT))
def test_ac4_ungueltige_ampel_werte_enden_mit_exit_2(tmp_path, fall):
    """GIVEN eine ungueltige --ampel-werte-Angabe (kein JSON, unbekannte Groesse,
    Wert keine Zahl, Ort-Nr ausserhalb/nicht numerisch)
    WHEN der Validator startet (echter Prozess, Log in tmp_path)
    THEN endet er mit Exit 2 und einer Meldung zu --ampel-werte (nicht mit dem
    argparse-Abbruch "unrecognized arguments")."""
    eml, konfig = _eml_und_konfig(tmp_path)
    lauf, _log = validator_lauf(tmp_path, "email_spec_validator", eml, "--konfig", konfig,
                                "--ampel-werte", _KAPUTT[fall], im_server=True)
    aus = lauf.stdout + lauf.stderr
    assert lauf.returncode == 2, aus
    assert "unrecognized arguments" not in aus and "--ampel-werte" in aus, aus


def test_ac4_ampel_werte_ohne_konfig_endet_mit_exit_2(tmp_path):
    """GIVEN --ampel-werte ohne --konfig
    WHEN der Validator startet
    THEN Exit 2 mit Hinweis, dass --ampel-werte nur mit --konfig wirkt."""
    eml, _konfig = _eml_und_konfig(tmp_path)
    lauf, _log = validator_lauf(tmp_path, "email_spec_validator", eml,
                                "--ampel-werte", json.dumps(rohwerte()), im_server=True)
    aus = lauf.stdout + lauf.stderr
    assert lauf.returncode == 2, aus
    assert "unrecognized arguments" not in aus and "--ampel-werte" in aus and "--konfig" in aus, aus


def test_ac4_gueltiger_aufruf_prueft_die_mail_exit_0(tmp_path):
    """GIVEN die echte Einfach-Mail als .eml, ihre Konfiguration und gueltige Rohwerte
    WHEN der Validator als Prozess mit --konfig und --ampel-werte laeuft
    THEN Exit 0: die Rohwerte erreichen die Pruefung (ohne sie waere die Farbe
    nicht pruefbar und der Lauf Exit 1)."""
    eml, konfig = _eml_und_konfig(tmp_path)
    lauf, _log = validator_lauf(tmp_path, "email_spec_validator", eml, "--konfig", konfig,
                                "--ampel-werte", json.dumps(rohwerte()), im_server=True)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr


# =========================================================================== #
# AC-5: Trip-Parser unveraendert (Regressionsschutz, heute gruen)
# =========================================================================== #
_TRIP_GUELTIG = {
    '{"wind": {"1": [10, 20.5, null]}}': {"wind": {"1": [10, 20.5, None]}},
    '{"wind": {"1": [1]}, "gust": {"2": [3.0]}}': {"wind": {"1": [1]}, "gust": {"2": [3.0]}},
    '{"visibility": {"3": [8.0]}, "dewpoint": {"1": [-2]}}':
        {"visibility": {"3": [8.0]}, "dewpoint": {"1": [-2]}},
}
_TRIP_UNGUELTIG = {
    "kein json": "kein JSON (Expecting value: line 1 column 1 (char 0))",
    "[]": "kein nicht-leeres JSON-Objekt",
    "{}": "kein nicht-leeres JSON-Objekt",
    # Groessenliste = Spaltenkonstante, die der alte Trip-Parser im Text nannte
    # (``list(_AMPEL_SPALTEN)``, waechst mit neuen Spalten wie snow_depth #2799);
    # das Textformat bleibt woertlich geprueft.
    '{"sunshine": {"1": [1]}}': "'sunshine' ist keine Ampel-Groesse {groessen}",
    '{"wind": []}': "wind: erwartet ein Objekt Segment-ID -> Rohwerte je Stunde",
    '{"wind": {}}': "wind: erwartet ein Objekt Segment-ID -> Rohwerte je Stunde",
    '{"wind": {"x": [1]}}': "wind: Segment-ID 'x' ist nicht numerisch",
    # Zusatzschluessel der Orte gilt NICHT fuer den Trip.
    '{"wind": {"uebersicht": [1]}}': "wind: Segment-ID 'uebersicht' ist nicht numerisch",
    '{"wind": {"²": [1]}}': "wind: Segment-ID '²' ist nicht numerisch",
    '{"wind": {"1": "viel"}}': "wind Segment 1: Rohwerte sind keine Liste von Zahlen",
    '{"wind": {"1": [true]}}': "wind Segment 1: Rohwerte sind keine Liste von Zahlen",
    '{"wind": {"1": ["3"]}}': "wind Segment 1: Rohwerte sind keine Liste von Zahlen",
}


def test_ac5_trip_parser_signatur_unveraendert(bmv):
    """GIVEN der Trip-Validator nach der Verallgemeinerung des Parsers
    WHEN seine Signatur gelesen wird
    THEN nimmt ``ampel_werte_parsen`` weiterhin genau einen Text."""
    assert list(inspect.signature(bmv.ampel_werte_parsen).parameters) == ["text"]


@pytest.mark.parametrize("text", list(_TRIP_GUELTIG))
def test_ac5_trip_parser_gueltige_eingaben_gleiches_ergebnis(bmv, text):
    """GIVEN eine gueltige Trip-Angabe WHEN geparst THEN dasselbe Ergebnis wie vorher."""
    assert bmv.ampel_werte_parsen(text) == _TRIP_GUELTIG[text]


@pytest.mark.parametrize("text", list(_TRIP_UNGUELTIG))
def test_ac5_trip_parser_ungueltige_eingaben_gleicher_fehlertext(bmv, text):
    """GIVEN eine ungueltige Trip-Angabe WHEN geparst THEN ValueError mit
    wortgleichem Fehlertext wie vorher (auch: Orte-Schluessel 'uebersicht'
    bleibt beim Trip ungueltig)."""
    with pytest.raises(ValueError) as exc:
        bmv.ampel_werte_parsen(text)
    erwartet = _TRIP_UNGUELTIG[text].replace("{groessen}", str(list(bmv._AMPEL_SPALTEN)))
    assert str(exc.value) == erwartet


# =========================================================================== #
# AC-6: Wind-Zelle mit Kompass -- Windstufe ist Untergrenze
# =========================================================================== #
def _richtungs_mail() -> dict:
    mail = orte_mail("raw", ampel=AMPEL_RICHTUNG)
    attrs, inhalt = stundenzelle(mail["html"], 2, 4, "Wind")   # Sulden 12:00, "22 SW"
    assert _text(inhalt) == "22 SW", f"Testaufbau: Sulden 12:00 zeigt {_text(inhalt)!r}"
    # Windstufe 22 km/h bei Grenzen 20/25/60 = gelb; Richtung (S/SW, 22 >= 22) hebt auf rot.
    assert toenung(attrs) == "red", f"Vorbedingung: Wind-Zelle angehoben, ist {toenung(attrs)}"
    return mail


def test_ac6_wind_mit_kompass_farbe_unter_windstufe_macht_rot(esv):
    """GIVEN die echte Roh-Mail mit Windrichtung (Kompass in der Wind-Zelle),
    Sulden 12:00 = 22 km/h (Windstufe gelb), vom Renderer auf rot angehoben
    WHEN die Toenung auf gruen (unter die Windstufe) gesetzt wird
    THEN meldet der Validator einen Fehler zu Wind, Ort und Stunde
    (heute: Farbe im Stundenverlauf ungeprueft -> gruen)."""
    mail = _richtungs_mail()
    falsch = aendere_stundenzelle(mail["html"], 2, 4, "Wind", toenung_auf("transparent"))
    ok, fehler = pruefe(esv, mail, html=falsch, ampel_werte=rohwerte())
    treffer = [f for f in fehler if "Ampelfarbe" in f and "Stundenverlauf" in f and "'Wind'" in f
               and nennt_ort(f, 2, "Sulden") and re.search(r"\b12(:00)?\b", f)]
    assert not ok and treffer, f"Wind unter der Windstufe besteht: {fehler}"


def test_ac6_angehobene_oder_hoehere_farbe_besteht(esv):
    """GIVEN dieselbe Mail
    WHEN die Wind-Zelle unveraendert (rot, angehoben) bleibt bzw. auf orange
    (ueber der Windstufe gelb) gesetzt wird
    THEN keine Ampelfarbe-Meldung zur Wind-Spalte -- die genaue Richtungsstufe
    prueft weiter --windrichtung."""
    mail = _richtungs_mail()
    ok, fehler = pruefe(esv, mail, ampel_werte=rohwerte())
    assert ok and not farbmeldungen(fehler), fehler
    hoeher = aendere_stundenzelle(mail["html"], 2, 4, "Wind", toenung_auf(_TONE_CSS["orange"][0]))
    _ok, fehler = pruefe(esv, mail, html=hoeher, ampel_werte=rohwerte())
    assert not [f for f in farbmeldungen(fehler) if "'Wind'" in f], fehler


#: Adversary F002: Windrichtung im Modus "gegenwind" -- Orte haben keine
#: Fahrtrichtung, der Renderer hebt die Wind-Zelle mit Kompass NICHT an.
AMPEL_GEGENWIND = {"template": "allgemein", "metrics": {
    "wind": {"upper": {"yellow": 20, "orange": 25, "red": 60}},
    "wind_direction": {"enabled": True, "modus": "gegenwind"}}}


def test_ac6_gegenwind_modus_windstufe_ist_exakt_keine_untergrenze(esv):
    """GIVEN die echte Roh-Mail mit Windrichtung im Modus "gegenwind" (Kompass
    in der Wind-Zelle, keine Anhebung), Sulden 12:00 = 22 km/h -> gelb
    WHEN die Toenung auf orange (ueber der Windstufe) gesetzt wird
    THEN meldet der Validator "orange statt yellow" -- die Untergrenzen-Regel
    (AC-6) gilt nur im Sektor-Modus, in dem der Renderer anhebt."""
    mail = orte_mail("raw", ampel=AMPEL_GEGENWIND)
    attrs, inhalt = stundenzelle(mail["html"], 2, 4, "Wind")
    assert _text(inhalt) == "22 SW" and toenung(attrs) == "yellow", (
        f"Vorbedingung: Kompass, nicht angehoben -- ist {_text(inhalt)!r}/{toenung(attrs)}")
    ok, fehler = pruefe(esv, mail, ampel_werte=rohwerte())
    assert ok and not farbmeldungen(fehler), fehler
    hoeher = aendere_stundenzelle(mail["html"], 2, 4, "Wind", toenung_auf(_TONE_CSS["orange"][0]))
    ok, fehler = pruefe(esv, mail, html=hoeher, ampel_werte=rohwerte())
    treffer = [f for f in farbmeldungen(fehler) if "'Wind'" in f and nennt_ort(f, 2, "Sulden")
               and re.search(r"\b12(:00)?\b", f)]
    assert not ok and treffer, f"hoehere Farbe im Gegenwind-Modus besteht: {fehler}"
    assert any("orange statt yellow" in t for t in treffer), treffer


# =========================================================================== #
# Adversary F003: Metrik ohne Grenzen -- keine Farbpruefung, kein Absturz
# =========================================================================== #
#: Abo-Ampel: Boeen ohne jede Grenze (``null`` = offen, ADR-0106).
AMPEL_BOEEN_OFFEN = {"template": "allgemein", "metrics": {"gust": {"upper": None, "lower": None}}}


def test_metrik_ohne_grenzen_wird_nicht_farbgeprueft(esv):
    """GIVEN die echte Roh-Mail mit Boeen ohne Ampel-Grenzen (Zahlen, ungetoent)
    WHEN der Validator prueft -- auch nachdem eine Boeen-Zelle rot getoent wurde
    THEN gibt es keine Farbmeldung zu Boeen: ohne Grenze kein Soll (nie ein
    Absturz an der fehlenden Stufenmenge)."""
    mail = orte_mail("raw", ampel=AMPEL_BOEEN_OFFEN)
    _a, inhalt = stundenzelle(mail["html"], 2, 2, "Gust")
    assert re.search(r"\d", _text(inhalt)), f"Vorbedingung: Zahl in der Zelle, ist {inhalt!r}"
    ok, fehler = pruefe(esv, mail, ampel_werte=rohwerte())
    assert ok and not farbmeldungen(fehler), fehler
    rot = aendere_stundenzelle(mail["html"], 2, 2, "Gust", toenung_auf(_TONE_CSS["red"][0]))
    rot = aendere_uebersichtszelle(rot, "Böen", 2, toenung_auf(_TONE_CSS["red"][0]))
    _ok, fehler = pruefe(esv, mail, html=rot, ampel_werte=rohwerte())
    assert not [f for f in farbmeldungen(fehler) if "'Gust'" in f or "'Böen'" in f], fehler


# =========================================================================== #
# AC-7: Staging-Lauf setzt fuer Orts-Vergleiche die Roh-Form (RMW, kind=vergleich)
# =========================================================================== #
_ERSTANLAGE_ORTE = {"version": 1, "outlook_reports": ["morning"], "rows": [
    {"metric_id": "temperature", "places": {"sms": False}},
    {"metric_id": "wind", "formats": {"email": "simplified", "telegram": "simplified",
                                      "hourly": "simplified"}},
    {"metric_id": "gust", "places": {"telegram": False}, "formats": {"email": "simplified"}},
    {"metric_id": "cloud_total", "formats": {"email": "simplified", "hourly": "simplified"}},
    {"metric_id": "precipitation", "formats": {"hourly": "simplified"}},
]}


class _GoApiRand:
    """In-Memory-Rand der Go-API (Transport-Funktion des echten ``MailApi``):
    Orte und Compare-Presets anlegen/lesen; das Anlegen erzeugt eine Tabelle
    wie ``anlageTabelle``; ``PUT /api/briefings/<id>/placements`` nimmt die
    ganze Tabelle nur fuer ``kind=vergleich`` und ein eigenes Preset an
    (``BriefingPlacementsPutHandler``)."""

    def __init__(self):
        self.presets: dict[str, dict] = {}
        self.aufrufe: list[tuple] = []

    def __call__(self, methode, url, headers, body):
        teile = urlsplit(url)
        pfad, query = teile.path, parse_qs(teile.query)
        self.aufrufe.append((methode, pfad, query, copy.deepcopy(body)))
        if methode == "POST" and pfad == "/api/locations":
            return 201, body
        if methode == "POST" and pfad == "/api/compare/presets":
            oid = body.get("id") or f"p-{len(self.presets) + 1}"
            self.presets[oid] = {**body, "display_config": {
                "placements": copy.deepcopy(_ERSTANLAGE_ORTE)}}
            return 201, {**self.presets[oid], "id": oid}
        if methode == "GET" and pfad.startswith("/api/compare/presets/"):
            oid = pfad.rsplit("/", 1)[1]
            return (200, {**self.presets[oid], "id": oid}) if oid in self.presets else (404, {})
        treffer = re.fullmatch(r"/api/briefings/([^/]+)/placements", pfad)
        if methode == "PUT" and treffer:
            oid = treffer.group(1)
            if (query.get("kind") or [""])[0] != "vergleich" or oid not in self.presets:
                return 404, {"error": "not_found"}
            self.presets[oid]["display_config"]["placements"] = copy.deepcopy(body)
            return 200, {"placements": body}
        return 404, {"error": "not_found"}


def _werkzeug():
    name = "staging_mail_pruefen_d2"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, WERKZEUG)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def _bereite(konfig: bool) -> tuple[_GoApiRand, str]:
    w = _werkzeug()
    if "konfig" not in inspect.signature(w._bereite_compare).parameters:
        pytest.fail("_bereite_compare kennt keinen Schalter konfig (Roh-Form fuer Orte fehlt)")
    rand = _GoApiRand()
    api = w.MailApi("http://go.invalid", "http://kern.invalid", "geheim", rand)
    angelegt = {"orte": [], "preset": [], "trip": []}
    preset_id, _name = w._bereite_compare(api, "s1d2-aaaa", angelegt, 3, konfig=konfig)
    return rand, preset_id


def test_ac7_bereite_compare_setzt_roh_form_per_read_modify_write():
    """GIVEN ein Orts-Vergleich im Staging-Lauf mit --konfig, das Preset traegt
    nach der Anlage schon eine Tabelle mit fremden Eintraegen
    WHEN ``_bereite_compare`` das Test-Briefing vorbereitet
    THEN stehen E-Mail und Stundenverlauf der Ampel-Groessen auf Roh, alle
    anderen Eintraege sind unveraendert, und geschrieben wurde per
    ``PUT .../placements?kind=vergleich`` nach einem vorherigen Lesen."""
    rand, preset_id = _bereite(konfig=True)
    puts = [a for a in rand.aufrufe if a[0] == "PUT"]
    assert len(puts) == 1, rand.aufrufe
    assert puts[0][1] == f"/api/briefings/{preset_id}/placements"
    assert puts[0][2].get("kind") == ["vergleich"], puts[0][2]
    lesen = [i for i, a in enumerate(rand.aufrufe) if a[0] == "GET" and a[1].endswith(preset_id)]
    assert lesen and lesen[0] < rand.aufrufe.index(puts[0]), "kein Lesen vor dem Schreiben (RMW)"

    tabelle = rand.presets[preset_id]["display_config"]["placements"]
    zeilen = {z["metric_id"]: z for z in tabelle["rows"]}
    for mid in AMPEL4:
        formen = zeilen[mid].get("formats") or {}
        assert formen.get("email") == "raw" and formen.get("hourly") == "raw", (mid, formen)
    assert tabelle["version"] == 1 and tabelle["outlook_reports"] == ["morning"]
    assert [z["metric_id"] for z in tabelle["rows"][:5]] == [z["metric_id"] for z in _ERSTANLAGE_ORTE["rows"]]
    assert zeilen["temperature"] == {"metric_id": "temperature", "places": {"sms": False}}
    assert zeilen["cloud_total"]["formats"] == {"email": "simplified", "hourly": "simplified"}
    assert zeilen["wind"]["formats"] == {"email": "raw", "telegram": "simplified", "hourly": "raw"}
    assert zeilen["gust"]["places"] == {"telegram": False}


def test_ac7_ohne_konfig_bleibt_die_tabelle_unberuehrt():
    """GIVEN ein Staging-Lauf ohne --konfig
    WHEN ``_bereite_compare`` vorbereitet
    THEN wird keine Tabelle geschrieben (bisheriges Verhalten)."""
    rand, preset_id = _bereite(konfig=False)
    assert not [a for a in rand.aufrufe if a[0] == "PUT"], rand.aufrufe
    assert rand.presets[preset_id]["display_config"]["placements"] == _ERSTANLAGE_ORTE


# =========================================================================== #
# AC-8: korrekte Mail (Roh und Einfach, DE und EN) besteht mit Rohwerten
# =========================================================================== #
@pytest.mark.parametrize("fmt, lang", [("raw", "de"), ("simplified", "de"),
                                       ("raw", "en"), ("simplified", "en")])
def test_ac8_echte_mail_besteht_mit_konfig_und_rohwerten(esv, fmt, lang):
    """GIVEN eine korrekte, vom echten Renderer erzeugte Orte-Mail (Roh bzw.
    Einfach, deutsch bzw. englisch) und Rohwerte aus den Fixture-Datenpunkten
    WHEN der Validator mit --konfig und --ampel-werte laeuft (in-process, ohne
    Mock, ohne Gate-Log)
    THEN besteht sie ohne Meldung."""
    ok, fehler = pruefe(esv, orte_mail(fmt, lang=lang), ampel_werte=rohwerte())
    assert ok and fehler == [], fehler


# =========================================================================== #
# AC-9: zwei Nutzer, je eigene Konfiguration; Kreuzpruefung rot
# =========================================================================== #
def test_ac9_zwei_nutzer_eigene_konfig_gruen_kreuzpruefung_rot(esv):
    """GIVEN Nutzer A (Einfach, Vorlage allgemein) und Nutzer B (Roh, eigene
    Windgrenzen 20/25/60), je mit eigener Mail und Rohwerten
    WHEN jede Mail gegen ihre eigene Konfiguration geprueft wird
    THEN bestehen beide; die Mail von B gegen das Soll von A scheitert mit einer
    Ampelfarbe-Meldung."""
    uid_a, uid_b = profil_anlegen(), profil_anlegen()
    assert uid_a != uid_b and "default" not in (uid_a, uid_b)
    mail_a = orte_mail("simplified", uid=uid_a)
    mail_b = orte_mail("raw", ampel=AMPEL_B, uid=uid_b)
    assert mail_a["uid"] == uid_a and mail_b["uid"] == uid_b
    for mail in (mail_a, mail_b):
        ok, fehler = pruefe(esv, mail, ampel_werte=rohwerte())
        assert ok, (mail["uid"], fehler)
    ok, fehler = pruefe(esv, mail_b, konfig=mail_a["konfig"], ampel_werte=rohwerte())
    assert not ok and any("Ampelfarbe" in f for f in fehler), (
        f"Mail von B besteht gegen das Soll von A: {fehler}")


# =========================================================================== #
# AC-10: keine neuen Produktimporte im Pruefcode (Regressionsschutz, heute gruen)
# =========================================================================== #
#: Stand vor D2 (``ein_katalog_ausnahmen.json`` / Scan 28.11.).
_IMPORTE_HOECHSTENS = {".claude/hooks/_soll_aus_konfiguration.py": 27,
                       ".claude/hooks/email_spec_validator.py": 4,
                       ".claude/hooks/_mail_trust.py": 3}


def test_ac10_kein_neuer_produktimport_und_ausnahmeliste_waechst_nicht():
    """GIVEN der Pruefcode der Validatoren nach dieser Scheibe
    WHEN die Produktimporte je Datei gezaehlt werden
    THEN liegt keine Datei ueber dem Stand vor D2 (briefing_mail_validator 0),
    und die Ausnahmeliste der Ratsche fuehrt nicht mehr als diesen Stand."""
    from tests.helpers.katalog_verarbeitung_scan import (
        VALIDATOR_IMPORT, lade_ausnahmen, scanne_validatoren, zaehle,
    )

    ist = {d: a.get(VALIDATOR_IMPORT, 0) for d, a in zaehle(scanne_validatoren([HOOKS])).items()}
    zu_viel = {d: n for d, n in ist.items() if n > _IMPORTE_HOECHSTENS.get(d, 0)}
    assert not zu_viel, f"Validator-Produktimporte ueber dem Stand vor D2: {zu_viel}"
    liste = lade_ausnahmen()["eintraege"]
    gewachsen = {d: e.get(VALIDATOR_IMPORT, 0) for d, e in liste.items()
                 if d.startswith(".claude/hooks/")
                 and e.get(VALIDATOR_IMPORT, 0) > _IMPORTE_HOECHSTENS.get(d, 0)}
    assert not gewachsen, f"Ausnahmeliste gewachsen: {gewachsen}"


# =========================================================================== #
# AC-11: Farb-Abweichungen des Renderers nur als benannte Ausnahme mit Issue
# =========================================================================== #
_STELLEN = ("orte_uebersicht", "orte_stunden")


def ampel_ausnahmen_befunde(ausnahmen: object, hoechststand: int) -> list[str]:
    if not isinstance(ausnahmen, dict):
        return [f"AMPEL_AUSNAHMEN ist kein dict: {type(ausnahmen).__name__}"]
    befunde = []
    if len(ausnahmen) > hoechststand:
        befunde.append(f"{len(ausnahmen)} Ausnahmen ueber dem Hoechststand {hoechststand}")
    for name, a in ausnahmen.items():
        if not isinstance(a, dict) or not {"stelle", "metrik", "issue"} <= set(a):
            befunde.append(f"{name}: Felder {sorted(a) if isinstance(a, dict) else a}")
            continue
        if not re.fullmatch(r"#\d+", str(a["issue"])):
            befunde.append(f"{name}: ohne Issue-Nummer ({a['issue']!r})")
        if a["stelle"] not in _STELLEN or a["metrik"] not in AMPEL4 + ("temperature",):
            befunde.append(f"{name}: unbekannte Stelle/Metrik {a}")
    return befunde


def test_ac11_farb_ausnahmen_benannt_gezaehlt_soll_unveraendert(soll):
    """GIVEN der Pruefcode nach dieser Scheibe
    WHEN die benannten Farb-Ausnahmen gelesen werden
    THEN gibt es sie als ``AMPEL_AUSNAHMEN`` (je mit Issue-Nummer, Anzahl nicht
    ueber dem Hoechststand), und das Soll (Grenzen der Abo-Ampel, Vorlage
    allgemein) bleibt unveraendert."""
    assert hasattr(soll, "AMPEL_AUSNAHMEN"), "AMPEL_AUSNAHMEN fehlt im Pruefcode"
    befunde = ampel_ausnahmen_befunde(soll.AMPEL_AUSNAHMEN, HOECHSTSTAND_AMPEL_AUSNAHMEN)
    assert not befunde, "\n".join(befunde)
    grenzen = soll.orte_soll(orte_preset("simplified", metriken=METRIKEN), "de")["ampel"]
    erwartet = {"wind": {"yellow": 30, "orange": 50, "red": 70},
                "gust": {"yellow": 30, "orange": 45, "red": 60},
                "precipitation": {"yellow": 1, "orange": 5, "red": 10},
                "rain_probability": {"yellow": 30, "orange": 60, "red": 80}}
    ist = {m: {k: v for k, v in (grenzen[m]["upper"] or {}).items() if v is not None} for m in erwartet}
    assert ist == erwartet, ist


def test_ac11_eine_ausnahme_mehr_oder_ohne_issue_macht_rot(soll):
    """GIVEN die Zaehlung der Farb-Ausnahmen
    WHEN eine Ausnahme ueber den Hoechststand hinzukommt bzw. eine ohne Issue
    THEN scheitert die Pruefung (Gegenprobe)."""
    assert hasattr(soll, "AMPEL_AUSNAHMEN"), "AMPEL_AUSNAHMEN fehlt im Pruefcode"
    mehr = dict(soll.AMPEL_AUSNAHMEN)
    for i in range(HOECHSTSTAND_AMPEL_AUSNAHMEN + 1 - len(mehr)):
        mehr[f"zusatz_{i}"] = {"stelle": "orte_stunden", "metrik": "wind", "issue": "#1"}
    assert any("Hoechststand" in b for b in ampel_ausnahmen_befunde(mehr, HOECHSTSTAND_AMPEL_AUSNAHMEN))
    ohne = {"x": {"stelle": "orte_stunden", "metrik": "wind", "issue": "folgt"}}
    assert any("Issue" in b for b in ampel_ausnahmen_befunde(ohne, HOECHSTSTAND_AMPEL_AUSNAHMEN + 1))


# =========================================================================== #
# Adversary F004: Vergleichstabelle -- erste Abweichung je Zeile (AC-2-Regel)
# =========================================================================== #
def test_uebersicht_je_zeile_nur_die_erste_abweichung(esv):
    """GIVEN die echte Einfach-Mail, in der Boeen-Zeile der Vergleichstabelle
    zeigen Ort 1 (Kronplatz) und Ort 2 (Sulden) eine falsche Punktfarbe
    WHEN der Validator prueft
    THEN steht genau eine Boeen-Meldung, und zwar fuer Ort 1."""
    mail = orte_mail("simplified")
    html = mail["html"]
    for nr in (1, 2):
        _a, inhalt = uebersichtszelle(html, "Böen", nr)
        html = aendere_uebersichtszelle(html, "Böen", nr, punkt_auf(andere_stufe(punktstufe(inhalt))))
    ok, fehler = pruefe(esv, mail, html=html, ampel_werte=rohwerte())
    boeen = [f for f in fehler if "Ampelfarbe Vergleichstabelle" in f and "'Böen'" in f]
    assert not ok and len(boeen) == 1, f"erwartet genau eine Boeen-Meldung: {boeen}"
    assert nennt_ort(boeen[0], 1, "Kronplatz"), boeen


# =========================================================================== #
# Adversary F001: run_validation (IMAP-Weg) reicht --ampel-werte durch.
# Nur der IMAP-Abruf wird durch die lokale echte Mail ersetzt (Modul-Attribut,
# Muster #3232 ``_abruf_aus_datei``), alles andere ist der echte Code.
# =========================================================================== #
def test_run_validation_reicht_ampel_werte_durch(esv, monkeypatch):
    """GIVEN die echte Einfach-Mail (Ampelpunkte ohne Zahl) als Ergebnis des
    Mail-Abrufs und ihre Konfiguration
    WHEN ``run_validation`` mit ``ampel_werte`` laeuft
    THEN besteht sie ohne "Farbe nicht pruefbar"; ohne Rohwerte erscheint der
    Befund (Gegenprobe: die Rohwerte erreichen die Pruefung)."""
    mail = orte_mail("simplified")
    msg = _msg(mail["subject"], mail["html"], mail["plain"], "compare", lang=mail["lang"])
    assert callable(esv._fetch_latest_message)
    monkeypatch.setattr(esv, "_fetch_latest_message", lambda *a, **kw: msg)
    ok, fehler = esv.run_validation(3, lang="de", konfig=copy.deepcopy(mail["konfig"]),
                                    ampel_werte=rohwerte())
    assert ok and not farbmeldungen(fehler), fehler
    ok, fehler = esv.run_validation(3, lang="de", konfig=copy.deepcopy(mail["konfig"]))
    assert not ok and any("Farbe nicht pruefbar" in f for f in fehler), fehler
