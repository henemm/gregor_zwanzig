"""#3260 Schritt 1, Scheibe D1: Mail-Validatoren erwarten genau eine Form je Stelle.

SPEC: docs/specs/modules/feat_3260_s1d_validator_eine_form.md (AC-1 .. AC-10),
Soll-Tabelle: docs/specs/modules/feat_3122_was_steht_wo.md Teil A Nr. 4, ADR-0127.

Kern-Schicht, ohne Netz, ohne ``Mock()``/``patch()``: die Mails entstehen
in-process ueber den echten Versandweg (Orte: ``sende_orte_mail`` ->
``send_one_compare_preset``; Trip: ``render_trip_mit_ausblick`` ->
``NotificationService``), werden mit der Produktfunktion
``build_mime_message`` zur echten multipart/alternative-Mail und vom ECHTEN
Validator geprueft (``email_spec_validator.validate_message`` bzw.
``briefing_mail_validator.validate_message`` mit dem Soll aus der gespeicherten
Konfiguration, wie ``--konfig``). Gegenproben entstehen durch gezielte
Textaenderung genau einer Zelle der echten Mail.

Gate-Log (#3503): die Tests rufen nur ``validate_message`` auf; das Validator-
Log schreibt allein der CLI-Einstieg ``main()`` (``_write_validation_log``).
Kein Lauf hier hinterlaesst daher einen Eintrag im geteilten Gate-Log.

Das Soll (``SOLL_TABELLE``) steht von Hand aus der freigegebenen Tabelle hier
und importiert nichts aus Katalog oder Renderer (ADR-0127 Nr. 5); aus dem
Hook-Modul werden nur Beschriftungen (``_REG``-Spaltenkuerzel) gelesen.

Schnittstellen, die die Implementierung erfuellen muss
------------------------------------------------------
``.claude/hooks/_soll_aus_konfiguration.py``:

* Formkonstanten ``ZAHL, WORT, SYMBOL, AMPEL, KOMPASS`` =
  ``"zahl", "wort", "symbol", "ampel", "kompass"``; ``zellform(zelle, html)``
  liefert genau eine davon (leer/Platzhalter = ``None``).
* Jede Formen-Tabelle des Solls -- ``trip_soll()["formen_stunden"]``
  (Etappe und Nacht), ``trip_soll()["ausblick"]["formen"]``,
  ``orte_soll()["uebersicht_formen"]``, ``orte_soll()["ausblick"]["formen"]``
  und NEU ``orte_soll()["stunden_formen"]`` (Orte-Stundenverlauf, Schluessel =
  Spaltenkuerzel) -- bildet Spalte -> ``{"HTML": <Form>, "Klartext": <Form>}``
  ab, je Teil GENAU EINE Form als ``str`` (kein Tupel, kein Paar).
* ``darstellung_meldungen`` meldet ``... Spalte '<X>' soll <Formname> zeigen,
  zeigt ...`` mit genau einem Formnamen (kein "oder"); die Namen nennen die
  Form erkennbar: "Zahl", "Wortstufe", "Symbol", "Ampelpunkt", "Kompass".
* ``RENDERER_AUSNAHMEN`` (AC-10): ``dict`` Name -> ``{"stelle", "metrik",
  "teil", "modus", "ist", "issue"}`` mit ``stelle`` aus ``STELLEN`` unten,
  ``teil`` ``"HTML"|"Klartext"``, ``modus`` ``"roh"|"einfach"|None`` (None =
  beide), ``ist`` = vom Renderer gezeigte Form, ``issue`` = ``"#<Nummer>"``.
  Das Soll selbst bleibt unveraendert (AC-5 pinnt es); die Ausnahme wirkt nur
  beim Pruefen der Zelle. Anzahl <= ``HOECHSTSTAND_AUSNAHMEN`` (nur senken).

``.claude/hooks/email_spec_validator.py`` (nur mit ``--konfig``): Formpruefung
des Orte-Stundenverlaufs mit den Meldungen
``SOLL: Darstellung Stundenverlauf (HTML) ...`` bzw. ``(Klartext)``.

Messbefund am echten Renderer (Stand 28.11., AC-10): Trip-Sonnenstunden
Einfach = Symbol (z. B. 🌧️), Roh = Zahl ("1.0 h") -- wie Tabelle. Trip-
Gewitter Einfach HTML = Ampelpunkt, Text "mittel" -- wie Tabelle. Gewitter
Roh im HTML (Trip-Stundentabelle/Nacht, Orte-Vergleichstabelle) = Stufenwort
("mittel", "mittel · CAPE ...") statt Ampelpunkt -- Abweichung, benannte
Ausnahme noetig. Orte-Stundenverlauf und Ausblick zeigen Gewitter in beiden
Modi als Wort (keine Einfach-Form dort).
"""
from __future__ import annotations

import ast
import copy
import email
import importlib.util
import re
from pathlib import Path

import pytest

from tests.helpers.einstellung_gleich_mail_orte import (
    ORTE, preset_dict, profil_anlegen, sende_orte_mail,
)

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"

# --------------------------------------------------------------------------- #
# Soll von Hand (feat_3122 Teil A Nr. 4, Spec D1 Implementation Details Nr. 2)
# --------------------------------------------------------------------------- #
ZAHL, WORT, SYMBOL, AMPEL, KOMPASS = "zahl", "wort", "symbol", "ampel", "kompass"
FORMEN = {ZAHL, WORT, SYMBOL, AMPEL, KOMPASS}
STELLEN = ("trip_stunden", "trip_ausblick", "orte_uebersicht", "orte_stunden", "orte_ausblick")
MODI = ("roh", "einfach")

#: (Roh(HTML, Text), Einfach(HTML, Text))
AMPEL4 = ((ZAHL, ZAHL), (AMPEL, WORT))      # Wind, Boeen, Niederschlag, Regen-W.
WOLKE = ((ZAHL, ZAHL), (SYMBOL, SYMBOL))    # Bewoelkung; Trip-Sonnenstunden (Stundenwert)
SONNE_TAG = ((ZAHL, ZAHL), (WORT, WORT))    # Sonnenstunden als Tageswert (Orte, Ausblick)
RICHTUNG = ((ZAHL, ZAHL), (KOMPASS, KOMPASS))
GEWITTER = ((AMPEL, WORT), (AMPEL, WORT))   # AC-5: in Roh und Einfach gleich
TEMP = ((ZAHL, ZAHL), (ZAHL, ZAHL))

_AMPEL4 = {m: AMPEL4 for m in ("wind", "gust", "precipitation", "rain_probability")}
SOLL_TABELLE: dict[str, dict] = {
    "trip_stunden": {**_AMPEL4, "cloud_total": WOLKE, "sunshine": WOLKE, "thunder": GEWITTER,
                     "temperature": TEMP, "wind_direction": RICHTUNG},
    "trip_ausblick": {**_AMPEL4, "cloud_total": WOLKE, "sunshine": SONNE_TAG,
                      "temperature": TEMP},
    "orte_uebersicht": {**_AMPEL4, "cloud_total": WOLKE, "sunshine": SONNE_TAG,
                        "thunder": GEWITTER, "temperature": TEMP},
    "orte_stunden": {**_AMPEL4, "cloud_total": WOLKE, "temperature": TEMP},
    "orte_ausblick": {**_AMPEL4, "cloud_total": WOLKE, "sunshine": SONNE_TAG,
                      "wind_direction": RICHTUNG, "temperature": TEMP},
}
#: AC-10: Hoechststand benannter Renderer-Ausnahmen -- darf nur sinken.
HOECHSTSTAND_AUSNAHMEN = 0  # #3515: Gewitter Roh HTML ist Ampelpunkt, keine Ausnahme mehr

FMT = {"roh": "raw", "einfach": "simplified"}
ORTSNAMEN = {k: v[0] for k, v in ORTE.items()}
AGG = {"temperature": "max", "wind": "max", "gust": "max", "precipitation": "sum",
       "rain_probability": "max", "cloud_total": "avg", "sunshine": "sum", "thunder": "max",
       "wind_direction": "avg"}
TRIP_GRUPPE = ("temperature", "wind", "gust", "precipitation", "rain_probability",
               "cloud_total", "sunshine", "thunder")
PUNKT_SPAN = ('<span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
              'background:#d69500;"></span>')


def _lade(pfad: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(pfad))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def soll():
    return _lade(HOOKS / "_soll_aus_konfiguration.py", "_soll_aus_konfiguration_d1")


@pytest.fixture(scope="module")
def esv():
    return _lade(HOOKS / "email_spec_validator.py", "email_spec_validator_d1")


@pytest.fixture(scope="module")
def bmv():
    return _lade(HOOKS / "briefing_mail_validator.py", "briefing_mail_validator_d1")


# --------------------------------------------------------------------------- #
# Konfigurationen (rohes Persistenzformat mit Tabelle ``placements``)
# --------------------------------------------------------------------------- #
_AN = {"email": True, "telegram": True, "sms": True, "hourly": True, "outlook": True}


def orte_preset(fmt: str, *, metriken=tuple(AGG), hourly_fmt: str | None = None,
                email_fmt: str | None = None) -> dict:
    p = preset_dict("basis")
    p["id"] = "orte-eine-form"
    h, e = hourly_fmt or fmt, email_fmt or fmt
    p["display_config"] = {
        "active_metrics": [{"metric_id": m, "aggregation": AGG[m]} for m in metriken],
        "placements": {"version": 1, "outlook_reports": ["morning", "evening"], "rows": [
            {"metric_id": m, "places": dict(_AN),
             "formats": {"email": e, "telegram": e, "hourly": h, "outlook": e}}
            for m in metriken]},
    }
    return p


def trip_daten(fmt: str, gruppe=TRIP_GRUPPE) -> dict:
    from tests.tdd.test_einstellung_gleich_mail_trip_tabelle import tabelle, trip, zeile

    zeilen = [zeile(m, email=fmt, telegram=fmt, outlook=fmt) for m in gruppe]
    return trip(tabelle(zeilen, outlook_reports=["evening"]), folge=list(gruppe))


# --------------------------------------------------------------------------- #
# Mails (echter Versandweg, je Modus einmal je Modul)
# --------------------------------------------------------------------------- #
_CACHE: dict = {}


def orte_mail(fmt: str) -> dict:
    if ("orte", fmt) not in _CACHE:
        m = sende_orte_mail(orte_preset(fmt))
        _CACHE[("orte", fmt)] = {"html": m.html, "plain": m.plain, "subject": m.subject,
                                 "konfig": {"preset": m.roh, "orte": dict(ORTSNAMEN)}}
    return _CACHE[("orte", fmt)]


def trip_mail(monkeypatch, fmt: str) -> dict:
    if ("trip", fmt) not in _CACHE:
        from tests.tdd._einstellung_gleich_mail_trip_fixtures import mail_sendung
        from tests.tdd.test_einstellung_gleich_mail_trip_tabelle import senden

        daten = trip_daten(fmt)
        s = mail_sendung(senden(monkeypatch, copy.deepcopy(daten), "evening"))
        _CACHE[("trip", fmt)] = {"html": s["body"], "plain": s["plain_text_body"],
                                 "subject": s["subject"], "mail_type": s["mail_type"],
                                 "mail_format": s["mail_format"], "konfig": daten}
    return _CACHE[("trip", fmt)]


def _msg(subject: str, html: str, plain: str, mail_type: str, mail_format: str | None = None,
         lang: str = "de"):
    from output.channels.email import build_mime_message

    m = build_mime_message(subject=subject, body=html, from_addr="gregor@example.invalid",
                           to_header="gregor-test@example.invalid", reply_to=None, html=True,
                           plain_text_body=plain, mail_type=mail_type, mail_format=mail_format,
                           compare_hourly_enabled=True if mail_type == "compare" else None,
                           lang=lang)
    return email.message_from_bytes(m.as_bytes())


def pruefe_orte(esv, mail: dict, *, html: str | None = None, plain: str | None = None,
                konfig: dict | None = None) -> tuple[bool, list[str]]:
    """Alle Meldungen ausser der Ampelfarbe: die Farbe (mit ``--ampel-werte``)
    prueft ``test_validator_ampelfarbe_orte.py`` (#3260 S1d2); hier geht es um
    die Form je Zelle (wie ``pruefe_trip``)."""
    msg = _msg(mail["subject"], html if html is not None else mail["html"],
               plain if plain is not None else mail["plain"], "compare",
               lang=mail.get("lang", "de"))
    _ok, fehler = esv.validate_message(msg, konfig=copy.deepcopy(konfig or mail["konfig"]))
    fehler = [f for f in fehler if not f.startswith("SOLL: Ampelfarbe")]
    return not fehler, fehler


def pruefe_trip(bmv, soll, mail: dict, *, html: str | None = None,
                plain: str | None = None) -> list[str]:
    """Nur die Darstellungs-Meldungen (Form je Zelle); Ampelfarben ohne
    ``--ampel-werte`` sind hier nicht Gegenstand."""
    msg = _msg(mail["subject"], html if html is not None else mail["html"],
               plain if plain is not None else mail["plain"], mail["mail_type"], mail["mail_format"])
    _ok, fehler = bmv.validate_message(msg, soll=soll.soll_aus_daten(copy.deepcopy(mail["konfig"]), "de"))
    return [f for f in fehler if f.startswith("SOLL: Darstellung")]


# --------------------------------------------------------------------------- #
# Gezielte Verfaelschung genau einer Zelle
# --------------------------------------------------------------------------- #
_TABLE = re.compile(r"<table\b.*?</table>", re.S)
_TAGS = re.compile(r"<[^>]+>")


def _text(fragment: str) -> str:
    import html as html_mod

    return html_mod.unescape(_TAGS.sub("", fragment)).strip()


def tabelle_zelle(html: str, erste: str, spalte: str, neu: str, *, tabelle: int = 0,
                  zeile: int = 0) -> str:
    """Inhalt der Zelle (Spalte ``spalte``, Datenzeile ``zeile``) der
    ``tabelle``-ten Tabelle mit erster Kopfzelle ``erste`` durch ``neu`` ersetzen
    -- in jeder byte-gleichen Kopie der Tabelle (Desktop-/Mobilfassung), damit
    die Verfaelschung keine zusaetzliche Tabelle erzeugt."""
    tabellen = [m for m in _TABLE.finditer(html)
                if (k := re.findall(r"<th\b[^>]*>(.*?)</th>", m.group(0), re.S)) and _text(k[0]) == erste]
    assert len(tabellen) > tabelle, f"Testaufbau: keine {tabelle + 1}. Tabelle '{erste}'"
    m = tabellen[tabelle]
    block = m.group(0)
    kopf = [_text(k) for k in re.findall(r"<th\b[^>]*>(.*?)</th>", block, re.S)]
    assert spalte in kopf, f"Testaufbau: Spalte {spalte!r} fehlt in {kopf}"
    reihen = [r for r in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", block, re.S) if "<td" in r.group(1)]
    reihe = reihen[zeile]
    zellen = list(re.finditer(r"(<td\b[^>]*>)(.*?)(</td>)", reihe.group(0), re.S))
    z = zellen[kopf.index(spalte)]
    neue_reihe = reihe.group(0)[:z.start(2)] + neu + reihe.group(0)[z.end(2):]
    assert neue_reihe != reihe.group(0), "Testaufbau: Aenderung trifft die Zelle nicht"
    neuer_block = block[:reihe.start()] + neue_reihe + block[reihe.end():]
    return html.replace(block, neuer_block)


def uebersicht_zelle(html: str, label: str, neu: str, *, ort: int = 1) -> str:
    """Zelle des Orts ``ort`` in der Zeile ``label`` der Vergleichstabelle."""
    for r in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", html, re.S):
        zellen = list(re.finditer(r"(<t[hd]\b[^>]*>)(.*?)(</t[hd]>)", r.group(0), re.S))
        if zellen and _text(zellen[0].group(2)) == label:
            z = zellen[1 + ort]
            neu_r = r.group(0)[:z.start(2)] + neu + r.group(0)[z.end(2):]
            assert neu_r != r.group(0), "Testaufbau: Aenderung trifft die Zelle nicht"
            return html[:r.start()] + neu_r + html[r.end():]
    raise AssertionError(f"Testaufbau: Zeile {label!r} fehlt")


_STUNDE = re.compile(r"^   \d\d:\d\d  ")


def stundenzeile(plain: str, alt: str, neu: str, *, nr: int = 11) -> str:
    """In der ``nr``-ten Klartext-Stundenzeile (Standard: Sulden 10:00) genau
    ein Vorkommen ``alt`` durch ``neu`` ersetzen."""
    zeilen = plain.split("\n")
    idx = [i for i, z in enumerate(zeilen) if _STUNDE.match(z)][nr]
    assert alt in zeilen[idx], f"Testaufbau: {alt!r} fehlt in {zeilen[idx]!r}"
    zeilen[idx] = zeilen[idx].replace(alt, neu, 1)
    return "\n".join(zeilen)


def einmal(text: str, alt: str, neu: str) -> str:
    assert alt in text, f"Testaufbau: {alt!r} fehlt"
    return text.replace(alt, neu, 1)


def soll_teil(meldung: str) -> str:
    """Die Soll-Angabe einer Darstellungs-Meldung ("soll <X> zeigen")."""
    treffer = re.search(r" soll (.+?) zeigen", meldung)
    assert treffer, f"Meldung ohne Soll-Angabe: {meldung}"
    return treffer.group(1)


def _darstellung(fehler: list[str], was: str, teil: str, spalte: str) -> list[str]:
    return [f for f in fehler if f"Darstellung {was} ({teil})" in f and f"'{spalte}'" in f]


# =========================================================================== #
# AC-1: Orte-Stundenverlauf (HTML), genau die Form der Einstellung
# =========================================================================== #
@pytest.mark.parametrize("modus", MODI)
def test_ac1_unveraenderte_compare_mail_besteht_mit_konfig(esv, modus):
    """Gegenprobe (AC-1/AC-2/AC-7): die echte Mail besteht -- auch die Wind-Zelle
    mit angehaengter Windrichtung (Einfach Ampelpunkt + "S", Roh "18 S")."""
    ok, fehler = pruefe_orte(esv, orte_mail(FMT[modus]))
    assert ok, fehler


AC1_FAELLE = [
    ("einfach", "Wind", "20 SW"), ("einfach", "Wind", "mäßig SW"),
    ("einfach", "Gust", "37"), ("einfach", "Gust", "stark"),
    ("einfach", "Rain", "leicht"), ("einfach", "Rain%", "70%"),
    ("einfach", "Cloud", "wolkig"), ("einfach", "Cloud", "60"),
    ("roh", "Wind", PUNKT_SPAN + " SW"), ("roh", "Wind", "mäßig SW"),
    ("roh", "Gust", PUNKT_SPAN), ("roh", "Rain", "leicht"),
    ("roh", "Rain%", "unwahrscheinlich"), ("roh", "Cloud", "⛅"),
]


@pytest.mark.parametrize("modus, spalte, neu", AC1_FAELLE,
                         ids=[f"{m}-{s}-{i}" for i, (m, s, _n) in enumerate(AC1_FAELLE)])
def test_ac1_stundenzelle_in_falscher_form_macht_validator_rot(esv, modus, spalte, neu):
    mail = orte_mail(FMT[modus])
    falsch = tabelle_zelle(mail["html"], "Zeit", spalte, neu, tabelle=1, zeile=2)
    ok, fehler = pruefe_orte(esv, mail, html=falsch)
    treffer = _darstellung(fehler, "Stundenverlauf", "HTML", spalte)
    assert not ok and treffer, (
        f"Stundenverlauf {modus}: Spalte {spalte} zeigt {neu!r}, Validator meldet {fehler}")
    assert all(" oder " not in t for t in treffer), treffer


def test_ac1_bewoelkung_einfach_als_wort_meldet_symbol(esv):
    """AC-1/AC-4: Bewoelkung Einfach verlangt das Symbol; das Wort ist falsch."""
    mail = orte_mail("simplified")
    falsch = tabelle_zelle(mail["html"], "Zeit", "Cloud", "wolkig", tabelle=1, zeile=2)
    _ok, fehler = pruefe_orte(esv, mail, html=falsch)
    treffer = _darstellung(fehler, "Stundenverlauf", "HTML", "Cloud")
    assert treffer and "Symbol" in soll_teil(treffer[0]) and "Wort" not in soll_teil(treffer[0]), fehler


# =========================================================================== #
# AC-2: Orte-Stundenverlauf (Klartext), Zuordnung ueber das Kuerzel
# =========================================================================== #
AC2_FAELLE = [
    ("einfach", "Wind", "Wind mäßig SW", "Wind 20 SW"),
    ("einfach", "Gust", "Gust stark", "Gust 37"),
    ("einfach", "Rain", "Rain trocken", "Rain 0.8"),           # Kuerzel "Rain" vor "Rain%"
    ("einfach", "Rain%", "Rain% unwahrscheinlich", "Rain% 15%"),
    ("einfach", "Cloud", "Cloud ⛅", "Cloud wolkig"),
    ("einfach", "Cloud", "Cloud ⛅", "Cloud 60"),
    ("roh", "Wind", "Wind 20 SW", "Wind mäßig SW"),
    ("roh", "Gust", "Gust 37", "Gust sehr stark"),             # zweiwortige Stufe bis zum naechsten Kuerzel
    ("roh", "Rain", "Rain ·", "Rain leicht"),
    ("roh", "Rain%", "Rain% 15%", "Rain% unwahrscheinlich"),
    ("roh", "Cloud", "Cloud 60", "Cloud ⛅"),
]


@pytest.mark.parametrize("modus, spalte, alt, neu", AC2_FAELLE,
                         ids=[f"{m}-{s}-{i}" for i, (m, s, _a, _n) in enumerate(AC2_FAELLE)])
def test_ac2_klartext_stundenzelle_in_falscher_form_macht_validator_rot(esv, modus, spalte, alt, neu):
    mail = orte_mail(FMT[modus])
    ok, fehler = pruefe_orte(esv, mail, plain=stundenzeile(mail["plain"], alt, neu))
    treffer = _darstellung(fehler, "Stundenverlauf", "Klartext", spalte)
    assert not ok and treffer, (
        f"Klartext {modus}: {alt!r} -> {neu!r}, Validator meldet {fehler}")
    # Kollision Kuerzel/Wortstufe: nur die verfaelschte Spalte ist betroffen.
    andere = [f for f in fehler if "Darstellung Stundenverlauf" in f and f"'{spalte}'" not in f]
    assert not andere, f"falsch zugeordnete Zelle: {andere}"


def test_ac2_zweiwortige_wortstufe_wird_als_eine_zelle_gelesen(esv):
    """Gegenprobe Kollision: "Gust sehr stark" (Einfach) steht in der echten
    Mail und besteht; dieselbe Zeile mit "Gust 45" faellt auf."""
    mail = orte_mail("simplified")
    assert "Gust sehr stark  Rain" in mail["plain"], "Testaufbau: zweiwortige Stufe fehlt"
    ok, fehler = pruefe_orte(esv, mail)
    assert ok, fehler
    falsch = stundenzeile(mail["plain"], "Gust sehr stark  Rain", "Gust 45  Rain", nr=14)
    _ok, fehler = pruefe_orte(esv, mail, plain=falsch)
    assert _darstellung(fehler, "Stundenverlauf", "Klartext", "Gust"), fehler


# =========================================================================== #
# AC-3: genau eine Form je Zelle an jeder Stelle, Meldung ohne "oder"
# =========================================================================== #
def _formen_je_stelle(soll, modus: str) -> dict[str, dict]:
    trip = soll.soll_aus_daten(trip_daten(FMT[modus]), "de")["je_report"]["evening"]
    trip_wdir = soll.soll_aus_daten(
        trip_daten(FMT[modus], ("temperature", "wind_direction")), "de")["je_report"]["evening"]
    orte = soll.orte_soll(orte_preset(FMT[modus]), "de")
    return {
        "trip_stunden": {**trip_wdir["formen_stunden"], **trip["formen_stunden"]},
        "trip_ausblick": (trip.get("ausblick") or {}).get("formen") or {},
        "orte_uebersicht": orte.get("uebersicht_formen") or {},
        "orte_stunden": orte.get("stunden_formen"),
        "orte_ausblick": (orte.get("ausblick") or {}).get("formen") or {},
    }


def _label(soll, stelle: str, mid: str) -> str:
    if stelle == "orte_uebersicht":
        return soll._uebersicht_labels([(mid, AGG[mid])], "de")[0]
    return soll._REG[mid].col_label


@pytest.mark.parametrize("modus", MODI)
def test_ac3_jede_soll_zelle_erlaubt_genau_eine_form(soll, modus):
    formen = _formen_je_stelle(soll, modus)
    assert formen["orte_stunden"], "Orte-Stundenverlauf hat kein Form-Soll ('stunden_formen')"
    mehrdeutig = [f"{stelle} {spalte} {teil}: {wert!r}"
                  for stelle, tabelle in formen.items() for spalte, je_teil in tabelle.items()
                  for teil in ("HTML", "Klartext")
                  if not (isinstance(wert := je_teil.get(teil), str) and wert in FORMEN)]
    assert not mehrdeutig, "Soll nicht genau eine Form:\n" + "\n".join(mehrdeutig)


@pytest.mark.parametrize("modus", MODI)
def test_ac3_soll_entspricht_der_handgeschriebenen_tabelle(soll, modus):
    formen = _formen_je_stelle(soll, modus)
    i = MODI.index(modus)
    abweichung = []
    for stelle, metriken in SOLL_TABELLE.items():
        for mid, paar in metriken.items():
            label = _label(soll, stelle, mid)
            erwartet = {"HTML": paar[i][0], "Klartext": paar[i][1]}
            ist = (formen[stelle] or {}).get(label)
            if ist != erwartet:
                abweichung.append(f"{stelle} {mid} ({label}) {modus}: {ist} statt {erwartet}")
    assert not abweichung, "\n".join(abweichung)


_PROBE = {ZAHL: "42", WORT: "mäßig", SYMBOL: "⛅"}


@pytest.mark.parametrize("modus", MODI)
def test_ac3_meldung_nennt_genau_eine_soll_form_ohne_oder(soll, modus):
    """Je Soll-Zelle eine Probe in anderer Form durch die echte Meldungsmechanik
    (``darstellung_meldungen``): genau eine Meldung, ohne "oder"."""
    probleme = []
    for stelle, tabelle in _formen_je_stelle(soll, modus).items():
        for spalte, je_teil in (tabelle or {}).items():
            for teil, html in (("HTML", True), ("Klartext", False)):
                soll_form = je_teil.get(teil)
                erlaubt = {soll_form} if isinstance(soll_form, str) else set(soll_form or ())
                probe = next(p for f, p in _PROBE.items() if f not in erlaubt)
                meldungen = soll.darstellung_meldungen(stelle, [[[(spalte, probe)]]], tabelle, teil, html)
                if len(meldungen) != 1 or " oder " in meldungen[0]:
                    probleme.append(f"{stelle} {spalte} {teil} Probe {probe!r}: {meldungen}")
    assert not probleme, "\n".join(probleme)


def test_ac3_zellform_unterscheidet_fuenf_formen(soll):
    assert (soll.ZAHL, soll.WORT, soll.SYMBOL, soll.AMPEL, soll.KOMPASS) == (
        ZAHL, WORT, SYMBOL, AMPEL, KOMPASS)
    faelle = {("45 km/h", False): ZAHL, ("200 °", False): ZAHL, ("mäßig", False): WORT,
              ("sehr wahrscheinlich", False): WORT, ("wolkig", False): WORT,
              ("⛅", False): SYMBOL, ("🌥️", False): SYMBOL, ("🌧️", False): SYMBOL,
              ("☀️", False): SYMBOL, ("SW", False): KOMPASS, ("N", False): KOMPASS,
              ("NO", False): KOMPASS, (PUNKT_SPAN, True): AMPEL, ("–", False): None}
    ist = {k: soll.zellform(*k) for k in faelle}
    assert ist == faelle, {k: (ist[k], v) for k, v in faelle.items() if ist[k] != v}


# =========================================================================== #
# AC-4: Bewoelkung als Wort statt Symbol, Windrichtung als Grad statt Kompass
# =========================================================================== #
def _ac4_faelle():
    return [
        ("Vergleichstabelle", "HTML", "Bewölkung", "Symbol",
         lambda m: (uebersicht_zelle(m["html"], "Bewölkung", "wolkig"), None)),
        ("Vergleichstabelle", "Klartext", "Bewölkung", "Symbol",
         lambda m: (None, einmal(m["plain"], "   Bewölkung: ⛅", "   Bewölkung: wolkig"))),
        ("Ausblick", "HTML", "WDir", "Kompass",
         lambda m: (tabelle_zelle(m["html"], "Tag", "WDir", "200 °"), None)),
        ("Ausblick", "Klartext", "WDir", "Kompass",
         lambda m: (None, einmal(m["plain"], "WDir S\n", "WDir 200 °\n"))),
    ]


@pytest.mark.parametrize("fall", range(4), ids=["wolke-html", "wolke-text", "wdir-html", "wdir-text"])
def test_ac4_falsche_einfach_form_meldet_die_erwartete_form(esv, fall):
    was, teil, spalte, erwartet, aenderung = _ac4_faelle()[fall]
    mail = orte_mail("simplified")
    html, plain = aenderung(mail)
    ok, fehler = pruefe_orte(esv, mail, html=html, plain=plain)
    treffer = _darstellung(fehler, was, teil, spalte)
    assert not ok and treffer, fehler
    angabe = soll_teil(treffer[0])
    assert erwartet in angabe and " oder " not in angabe, treffer[0]
    assert not any(w in angabe for w in ("Wort", "Zahl")), treffer[0]


# =========================================================================== #
# AC-5: Gewitter -- HTML Ampelpunkt, Text Stufenwort, in Roh und Einfach gleich
# =========================================================================== #
@pytest.mark.parametrize("modus", MODI)
def test_ac5_gewitter_soll_html_ampel_text_wort_in_beiden_modi(soll, modus):
    formen = _formen_je_stelle(soll, modus)
    erwartet = {"HTML": AMPEL, "Klartext": WORT}
    assert formen["trip_stunden"].get(soll._REG["thunder"].col_label) == erwartet, formen["trip_stunden"]
    assert formen["orte_uebersicht"].get(_label(soll, "orte_uebersicht", "thunder")) == erwartet, (
        formen["orte_uebersicht"])


@pytest.mark.parametrize("modus", MODI)
def test_ac5_trip_mail_gewitter_besteht_unveraendert(monkeypatch, bmv, soll, modus):
    assert pruefe_trip(bmv, soll, trip_mail(monkeypatch, FMT[modus])) == []


@pytest.mark.parametrize("modus, teil", [(m, t) for m in MODI for t in ("HTML", "Klartext")])
def test_ac5_trip_gewitter_zelle_als_zahl_macht_validator_rot(monkeypatch, bmv, soll, modus, teil):
    mail = trip_mail(monkeypatch, FMT[modus])
    if teil == "HTML":
        aend = {"html": tabelle_zelle(mail["html"], "Zeit", "Thdr", "3")}
    else:
        zeilen = mail["plain"].split("\n")
        i = next(j for j, z in enumerate(zeilen) if z.startswith("  08 "))
        zeilen[i] = re.sub(r"mittel(\s*)$", lambda t: "3".ljust(6) + t.group(1), zeilen[i])
        aend = {"plain": "\n".join(zeilen)}
    fehler = pruefe_trip(bmv, soll, mail, **aend)
    assert _darstellung(fehler, "Etappen-Stundentabelle", teil, "Thdr"), (
        f"Trip {modus}: Gewitter als Zahl im {teil} besteht: {fehler}")


@pytest.mark.parametrize("modus, teil", [(m, t) for m in MODI for t in ("HTML", "Klartext")])
def test_ac5_orte_gewitter_zelle_als_zahl_macht_validator_rot(esv, modus, teil):
    mail = orte_mail(FMT[modus])
    if teil == "HTML":
        aend = {"html": uebersicht_zelle(mail["html"], "Gewitter", "3")}
    else:
        aend = {"plain": einmal(mail["plain"], "   Gewitter: mittel · CAPE, Blitzdichte · Hagel: ja",
                                "   Gewitter: 3")}
    ok, fehler = pruefe_orte(esv, mail, **aend)
    assert not ok and _darstellung(fehler, "Vergleichstabelle", teil, "Gewitter"), fehler


def test_ac5_gewitter_einfach_als_wort_statt_ampel_bleibt_rot(esv):
    """Eine Renderer-Ausnahme fuer Gewitter Roh darf Einfach nicht lockern."""
    mail = orte_mail("simplified")
    ok, fehler = pruefe_orte(esv, mail, html=uebersicht_zelle(mail["html"], "Gewitter", "mittel"))
    assert not ok and _darstellung(fehler, "Vergleichstabelle", "HTML", "Gewitter"), fehler


# =========================================================================== #
# AC-6: Soll von Hand -- keine Importe AMPEL_METRIC_IDS / OUTLOOK_FRIENDLY_CAPABLE
# =========================================================================== #
_VERBOTEN = {"AMPEL_METRIC_IDS", "OUTLOOK_FRIENDLY_CAPABLE"}
_VALIDATOR_DATEIEN = ("_soll_aus_konfiguration.py", "email_spec_validator.py",
                      "briefing_mail_validator.py")


def _namen(pfad: Path) -> set[str]:
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen: set[str] = set()
    for k in ast.walk(baum):
        if isinstance(k, ast.alias):
            namen |= {k.name, k.asname or k.name}
        elif isinstance(k, ast.Name):
            namen.add(k.id)
        elif isinstance(k, ast.Attribute):
            namen.add(k.attr)
        elif isinstance(k, ast.Constant) and isinstance(k.value, str):
            namen.add(k.value)
    return namen


@pytest.mark.parametrize("datei", _VALIDATOR_DATEIEN)
def test_ac6_validator_nutzt_ampel_und_ausblick_mengen_des_produkts_nicht(datei):
    treffer = _namen(HOOKS / datei) & _VERBOTEN
    assert not treffer, f"{datei} bezieht weiterhin {sorted(treffer)} aus dem Produkt"


def test_ac6_kein_neuer_produktimport_und_ausnahmeliste_geschrumpft():
    from tests.helpers.katalog_verarbeitung_scan import VALIDATOR_IMPORT, lade_ausnahmen, scanne_validatoren, zaehle

    #: Stand vor D1 (ein_katalog_ausnahmen.json): SOLL 29, ESV 4, _mail_trust 3.
    hoechstens = {".claude/hooks/_soll_aus_konfiguration.py": 27,
                  ".claude/hooks/email_spec_validator.py": 4,
                  ".claude/hooks/_mail_trust.py": 3}
    ist = {d: a.get(VALIDATOR_IMPORT, 0) for d, a in zaehle(scanne_validatoren([HOOKS])).items()}
    zu_viel = {d: n for d, n in ist.items() if n > hoechstens.get(d, 0)}
    assert not zu_viel, f"Validator-Produktimporte ueber dem Stand: {zu_viel}"
    liste = lade_ausnahmen()["eintraege"]
    eintrag = liste.get(".claude/hooks/_soll_aus_konfiguration.py", {}).get(VALIDATOR_IMPORT, 0)
    assert eintrag <= 27, f"Ausnahmeliste fuehrt fuer das Soll noch {eintrag} Importe (Soll <= 27)"


# =========================================================================== #
# AC-7: Trip-Mail und Compare-Mail -- Gegenprobe je Stelle
# =========================================================================== #
@pytest.mark.parametrize("modus", MODI)
def test_ac7_echte_trip_mail_besteht_ohne_darstellungsfehler(monkeypatch, bmv, soll, modus):
    assert pruefe_trip(bmv, soll, trip_mail(monkeypatch, FMT[modus])) == []


def _nacht_wolke(plain: str) -> str:
    zeilen = plain.split("\n")
    i = next(j for j, z in enumerate(zeilen) if z.startswith("  14 "))
    assert "⛅       " in zeilen[i], zeilen[i]
    zeilen[i] = zeilen[i].replace("⛅       ", "wolkig  ", 1)
    return "\n".join(zeilen)


TRIP_STELLEN = {
    "etappe-wolke-html": ("Etappen-Stundentabelle", "HTML", "Cloud",
                          lambda m: {"html": tabelle_zelle(m["html"], "Zeit", "Cloud", "wolkig")}),
    "etappe-sonne-html": ("Etappen-Stundentabelle", "HTML", "Sun",
                          lambda m: {"html": tabelle_zelle(m["html"], "Zeit", "Sun", "sonnig")}),
    "nacht-wolke-text": ("Nachttabelle", "Klartext", "Cloud", lambda m: {"plain": _nacht_wolke(m["plain"])}),
    "ausblick-sonne-html": ("Ausblick", "HTML", "Sun",
                            lambda m: {"html": tabelle_zelle(m["html"], "Tag", "Sun", "☀️")}),
    "ausblick-sonne-text": ("Ausblick", "Klartext", "Sun",
                            lambda m: {"plain": einmal(m["plain"], "Sun sonnig  ", "Sun ☀️  ")}),
}


@pytest.mark.parametrize("fall", list(TRIP_STELLEN))
def test_ac7_trip_verfaelschte_zellform_je_stelle_macht_validator_rot(monkeypatch, bmv, soll, fall):
    was, teil, spalte, aenderung = TRIP_STELLEN[fall]
    mail = trip_mail(monkeypatch, "simplified")
    fehler = pruefe_trip(bmv, soll, mail, **aenderung(mail))
    assert _darstellung(fehler, was, teil, spalte), f"{fall}: Validator meldet {fehler}"


ORTE_STELLEN = {
    "uebersicht-sonne-html": ("Vergleichstabelle", "HTML", "Sonnenstunden",
                              lambda m: {"html": uebersicht_zelle(m["html"], "Sonnenstunden", "☀️")}),
    "ausblick-wolke-text": ("Ausblick", "Klartext", "Cloud",
                            lambda m: {"plain": einmal(m["plain"], "Cloud ⛅  Sun", "Cloud wolkig  Sun")}),
    "ausblick-wolke-html": ("Ausblick", "HTML", "Cloud",
                            lambda m: {"html": tabelle_zelle(m["html"], "Tag", "Cloud", "wolkig")}),
}


@pytest.mark.parametrize("fall", list(ORTE_STELLEN))
def test_ac7_orte_verfaelschte_zellform_je_stelle_macht_validator_rot(esv, fall):
    was, teil, spalte, aenderung = ORTE_STELLEN[fall]
    mail = orte_mail("simplified")
    ok, fehler = pruefe_orte(esv, mail, **aenderung(mail))
    assert not ok and _darstellung(fehler, was, teil, spalte), f"{fall}: {fehler}"


# =========================================================================== #
# AC-8: zwei Nutzer, je eigene Konfiguration; Kreuzpruefung rot
# =========================================================================== #
def test_ac8_zwei_nutzer_eigene_konfig_gruen_kreuzpruefung_rot(esv):
    """A: Stundenverlauf Einfach, B: Stundenverlauf Roh (Vergleichstabelle und
    Ausblick bei beiden Roh) -- der Unterschied steckt allein im Stundenverlauf."""
    uid_a, uid_b = profil_anlegen(), profil_anlegen()
    assert uid_a != uid_b and "default" not in (uid_a, uid_b)
    mails = {}
    for uid, h in ((uid_a, "simplified"), (uid_b, "raw")):
        m = sende_orte_mail(orte_preset("raw", hourly_fmt=h), uid=uid)
        mails[uid] = {"html": m.html, "plain": m.plain, "subject": m.subject,
                      "konfig": {"preset": m.roh, "orte": dict(ORTSNAMEN)}}
    assert mails[uid_a]["html"] != mails[uid_b]["html"], "Vorbedingung: Mails unterscheiden sich"
    for uid in (uid_a, uid_b):
        ok, fehler = pruefe_orte(esv, mails[uid])
        assert ok, (uid, fehler)
    ok, fehler = pruefe_orte(esv, mails[uid_b], konfig=mails[uid_a]["konfig"])
    assert not ok and any("Darstellung Stundenverlauf" in f for f in fehler), (
        f"Mail von B (Roh) besteht gegen das Soll von A (Einfach): {fehler}")


# =========================================================================== #
# AC-9: Adversary liest bei Scheiben-Specs die Epic-Spec / das Epic-Issue
# =========================================================================== #
def test_ac9_adversary_anleitung_verlangt_epic_spec_bei_scheiben():  # doc-compliance-test
    text = (ROOT / ".claude" / "agents" / "implementation-validator.md").read_text(encoding="utf-8")
    absaetze = [a for a in re.split(r"\n\s*\n", text) if "Scheibe" in a]
    assert absaetze, "kein Abschnitt zu Scheiben"
    passend = [a for a in absaetze
               if "Frontmatter" in a and "Epic-Spec" in a and "Epic-Issue" in a
               and re.search(r"\blies", a) and re.search(r"pr(ü|ue)f", a)]
    assert passend, ("Anleitung verlangt nicht: bei Scheiben-Spec (Frontmatter/Bezug auf ein Epic) "
                     "Epic-Spec bzw. Epic-Issue selbst lesen und dagegen pruefen")


# =========================================================================== #
# AC-10: benannte Renderer-Ausnahmen, gezaehlt, nur sinkend
# =========================================================================== #
_AUSNAHME_FELDER = {"stelle", "metrik", "teil", "modus", "ist", "issue"}


def ausnahmen_befunde(ausnahmen: object, hoechststand: int) -> list[str]:
    if not isinstance(ausnahmen, dict):
        return [f"RENDERER_AUSNAHMEN ist kein dict: {type(ausnahmen).__name__}"]
    befunde = []
    if len(ausnahmen) > hoechststand:
        befunde.append(f"{len(ausnahmen)} Ausnahmen ueber dem Hoechststand {hoechststand}")
    for name, a in ausnahmen.items():
        if not isinstance(a, dict) or set(a) != _AUSNAHME_FELDER:
            befunde.append(f"{name}: Felder {sorted(a) if isinstance(a, dict) else a}")
            continue
        if not re.fullmatch(r"#\d+", str(a["issue"])):
            befunde.append(f"{name}: ohne Issue-Nummer ({a['issue']!r})")
        if a["stelle"] not in STELLEN or a["teil"] not in ("HTML", "Klartext") \
                or a["modus"] not in (*MODI, None) or a["ist"] not in FORMEN:
            befunde.append(f"{name}: unbekannte Stelle/Teil/Modus/Form {a}")
            continue
        paar = SOLL_TABELLE.get(a["stelle"], {}).get(a["metrik"])
        for i in [MODI.index(a["modus"])] if a["modus"] else [0, 1]:
            if paar and paar[i][0 if a["teil"] == "HTML" else 1] == a["ist"]:
                befunde.append(f"{name}: keine Abweichung vom Soll ({a['ist']})")
    return befunde


def test_ac10_renderer_ausnahmen_benannt_mit_issue_und_gezaehlt(soll):
    assert hasattr(soll, "RENDERER_AUSNAHMEN"), "RENDERER_AUSNAHMEN fehlt im Pruefcode"
    befunde = ausnahmen_befunde(soll.RENDERER_AUSNAHMEN, HOECHSTSTAND_AUSNAHMEN)
    assert not befunde, "\n".join(befunde)


def test_ac10_mehr_ausnahmen_als_hoechststand_macht_rot(soll):
    """Gegenprobe der Zaehlung: eine Ausnahme mehr als erlaubt scheitert."""
    assert hasattr(soll, "RENDERER_AUSNAHMEN"), "RENDERER_AUSNAHMEN fehlt im Pruefcode"
    mehr = dict(soll.RENDERER_AUSNAHMEN)
    for i in range(HOECHSTSTAND_AUSNAHMEN + 1 - len(mehr)):
        mehr[f"zusatz_{i}"] = {"stelle": "orte_stunden", "metrik": "wind", "teil": "HTML",
                               "modus": "einfach", "ist": WORT, "issue": "#1"}
    assert any("Hoechststand" in b for b in ausnahmen_befunde(mehr, HOECHSTSTAND_AUSNAHMEN))
    ohne_issue = {"x": {"stelle": "orte_stunden", "metrik": "wind", "teil": "HTML",
                        "modus": "einfach", "ist": WORT, "issue": "folgt"}}
    assert any("Issue" in b for b in ausnahmen_befunde(ohne_issue, HOECHSTSTAND_AUSNAHMEN))


def test_ac10_soll_bleibt_ampelpunkt_und_keine_ausnahme(soll):
    """#3515: Gewitter Roh zeigt im Renderer den Ampelpunkt; das Soll bleibt der
    Ampelpunkt (AC-5) und es gibt keine benannte Ausnahme mehr."""
    assert hasattr(soll, "RENDERER_AUSNAHMEN"), "RENDERER_AUSNAHMEN fehlt im Pruefcode"
    assert dict(soll.RENDERER_AUSNAHMEN) == {}, (
        f"Gewitter-Ausnahmen muessen entfallen: {sorted(soll.RENDERER_AUSNAHMEN)}")
    for modus in MODI:
        formen = _formen_je_stelle(soll, modus)
        erwartet = {"HTML": AMPEL, "Klartext": WORT}
        assert formen["trip_stunden"].get(soll._REG["thunder"].col_label) == erwartet
        assert formen["orte_uebersicht"].get(_label(soll, "orte_uebersicht", "thunder")) == erwartet


# =========================================================================== #
# Nachbesserung Adversary F001: Kompakt-Ausblick (ASCII) -- eigenes Soll
# =========================================================================== #
def kompakt_mail(monkeypatch, fmt: str) -> dict:
    """Trip-Kompakt-Mail (ein ASCII-Textteil) ueber den echten Versandweg."""
    if ("kompakt", fmt) not in _CACHE:
        from tests.tdd._einstellung_gleich_mail_trip_fixtures import mail_sendung
        from tests.tdd.test_einstellung_gleich_mail_trip_tabelle import senden, tabelle, trip, zeile

        zeilen = [zeile(m, email=fmt, telegram=fmt, outlook=fmt) for m in TRIP_GRUPPE]
        daten = trip(tabelle(zeilen, outlook_reports=["evening"]), folge=list(TRIP_GRUPPE),
                     report_config={"email_format": "compact"})
        s = mail_sendung(senden(monkeypatch, copy.deepcopy(daten), "evening"))
        assert s["mail_format"] == "compact", "Vorbedingung: Kompakt-Mail"
        _CACHE[("kompakt", fmt)] = {"text": s["body"], "subject": s["subject"],
                                    "mail_type": s["mail_type"], "konfig": daten}
    return _CACHE[("kompakt", fmt)]


def pruefe_kompakt(bmv, soll, mail: dict, text: str | None = None) -> list[str]:
    from output.channels.email import build_mime_message

    m = build_mime_message(subject=mail["subject"], body=text if text is not None else mail["text"],
                           from_addr="gregor@example.invalid", to_header="gregor-test@example.invalid",
                           reply_to=None, html=False, plain_text_body=None,
                           mail_type=mail["mail_type"], mail_format="compact", lang="de")
    msg = email.message_from_bytes(m.as_bytes())
    _ok, fehler = bmv.validate_message(msg, soll=soll.soll_aus_daten(copy.deepcopy(mail["konfig"]), "de"))
    return [f for f in fehler if f.startswith("SOLL: Darstellung")]


def test_f001_kompakt_soll_bewoelkung_einfach_ist_wortstufe(soll):
    """Kompakt ist reines ASCII (ADR-0124 Nachtrag 2026-11-24 Nr. 6/9): dort
    steht die Bewoelkung Einfach als Wortstufe; HTML/Klartext bleiben Symbol."""
    s = soll.soll_aus_daten(trip_daten("simplified"), "de")["je_report"]["evening"]["ausblick"]
    assert s["formen_kompakt"]["Cloud"] == {"HTML": WORT, "Klartext": WORT}, s["formen_kompakt"]
    assert s["formen"]["Cloud"] == {"HTML": SYMBOL, "Klartext": SYMBOL}, s["formen"]


@pytest.mark.parametrize("modus", MODI)
def test_f001_echte_kompakt_mail_besteht(monkeypatch, bmv, soll, modus):
    mail = kompakt_mail(monkeypatch, FMT[modus])
    if modus == "einfach":
        assert "Cloud wolkig" in mail["text"], "Testaufbau: Kompakt-Ausblick ohne 'Cloud wolkig'"
    assert pruefe_kompakt(bmv, soll, mail) == []


@pytest.mark.parametrize("neu", ["Cloud 70", "Cloud ⛅"])
def test_f001_kompakt_bewoelkung_einfach_als_zahl_oder_symbol_rot(monkeypatch, bmv, soll, neu):
    mail = kompakt_mail(monkeypatch, "simplified")
    fehler = pruefe_kompakt(bmv, soll, mail, einmal(mail["text"], "Cloud wolkig", neu))
    treffer = [f for f in fehler if "Ausblick (Kompakt)" in f and "'Cloud'" in f]
    assert treffer and soll_teil(treffer[0]) == "Wortstufe", fehler


# =========================================================================== #
# Nachbesserung Adversary F003: Windrichtung in der Wind-Zelle zaehlt nicht
# =========================================================================== #
@pytest.mark.parametrize("modus", MODI)
def test_f003_wind_zelle_nur_mit_richtung_ohne_wert_besteht(esv, modus):
    """Fehlt der Windwert, haengt der Renderer die Richtung an den Strich an
    ("– S", compare_html ``hour_cell_texts``): die Richtung ist keine
    Wind-Form, die Zelle ist leer -- kein Darstellungsfehler (HTML und Text)."""
    mail = orte_mail(FMT[modus])
    html = tabelle_zelle(mail["html"], "Zeit", "Wind", "– SW", tabelle=1, zeile=2)
    alt = "Wind mäßig SW" if modus == "einfach" else "Wind 20 SW"
    ok, fehler = pruefe_orte(esv, mail, html=html, plain=stundenzeile(mail["plain"], alt, "Wind – SW"))
    assert ok, fehler


@pytest.mark.parametrize("modus, zelle", [("einfach", PUNKT_SPAN + " SW"), ("roh", "18 SW")])
def test_f003_wind_zelle_mit_richtung_besteht(esv, modus, zelle):
    mail = orte_mail(FMT[modus])
    ok, fehler = pruefe_orte(esv, mail, html=tabelle_zelle(mail["html"], "Zeit", "Wind", zelle,
                                                           tabelle=1, zeile=2))
    assert ok, fehler


# =========================================================================== #
# Nachbesserung Adversary F002: Wolkenarten und englische Mail
# =========================================================================== #
_WOLKENARTEN = ("cloud_low", "cloud_mid", "cloud_high")


@pytest.mark.parametrize("modus", MODI)
def test_f002_wolkenarten_soll_einfach_symbol_roh_zahl(soll, modus):
    erwartet = ({"HTML": SYMBOL, "Klartext": SYMBOL} if modus == "einfach"
                else {"HTML": ZAHL, "Klartext": ZAHL})
    trip = soll.soll_aus_daten(trip_daten(FMT[modus], ("temperature", *_WOLKENARTEN)),
                               "de")["je_report"]["evening"]
    p = preset_dict("basis")
    p["display_config"] = {
        "active_metrics": [{"metric_id": m, "aggregation": "avg"} for m in _WOLKENARTEN],
        "placements": {"version": 1, "rows": [
            {"metric_id": m, "places": dict(_AN), "formats": {"email": FMT[modus], "hourly": FMT[modus],
                                                              "outlook": FMT[modus]}}
            for m in _WOLKENARTEN]}}
    orte = soll.orte_soll(p, "de")
    abweichung = []
    for mid in _WOLKENARTEN:
        kurz, lang = soll._REG[mid].col_label, soll._uebersicht_labels([(mid, "avg")], "de")[0]
        for stelle, wert in (("trip_stunden", trip["formen_stunden"].get(kurz)),
                             ("trip_ausblick", trip["ausblick"]["formen"].get(kurz)),
                             ("orte_stunden", orte["stunden_formen"].get(kurz)),
                             ("orte_ausblick", orte["ausblick"]["formen"].get(kurz)),
                             ("orte_uebersicht", orte["uebersicht_formen"].get(lang))):
            if wert != erwartet:
                abweichung.append(f"{mid} {stelle}: {wert}")
    assert not abweichung, "\n".join(abweichung)


def orte_mail_en(fmt: str) -> dict:
    if ("orte_en", fmt) not in _CACHE:
        m = sende_orte_mail(orte_preset(fmt), language="en")
        _CACHE[("orte_en", fmt)] = {"html": m.html, "plain": m.plain, "subject": m.subject,
                                    "lang": "en", "konfig": {"preset": m.roh, "orte": dict(ORTSNAMEN)}}
    return _CACHE[("orte_en", fmt)]


@pytest.mark.parametrize("modus", MODI)
def test_f002_englische_compare_mail_besteht(esv, modus):
    ok, fehler = pruefe_orte(esv, orte_mail_en(FMT[modus]))
    assert ok, fehler


@pytest.mark.parametrize("richtung", ["E", "NE"])
def test_f002_englische_kompassrichtung_in_wind_zelle_besteht(esv, richtung):
    mail = orte_mail_en("simplified")
    ok, fehler = pruefe_orte(esv, mail, plain=stundenzeile(mail["plain"], "Wind moderate SW",
                                                            f"Wind moderate {richtung}"))
    assert ok, fehler


@pytest.mark.parametrize("alt, neu, spalte", [
    ("Wind moderate SW", "Wind 20 NE", "Wind"),
    ("Gust strong", "Gust 37", "Gust"),
    ("Cloud ⛅", "Cloud cloudy", "Cloud"),
])
def test_f002_englische_klartext_stundenzelle_in_falscher_form_rot(esv, alt, neu, spalte):
    mail = orte_mail_en("simplified")
    ok, fehler = pruefe_orte(esv, mail, plain=stundenzeile(mail["plain"], alt, neu))
    assert not ok and _darstellung(fehler, "Stundenverlauf", "Klartext", spalte), fehler
