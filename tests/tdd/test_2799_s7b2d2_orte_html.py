"""#3925 (#2799 S7b2f2c): HTML-Uebersicht der Orte-Mail zeigt Nullgrad- und
Schneefallgrenze absolut („2280 m"), getoent nach der Ortshoehe; dieselbe Zahl
in allen Orte-Kanaelen; ``email_spec_validator.py`` nimmt die absolute Mail an.

SPEC: docs/specs/fast/feat-3925-orte-absolut.md (AC-1 bis AC-8; Klartext,
Telegram und Kompakt im Einzelnen: ``test_2799_s7b2d1_orte.py``).

Bis zur Aktivierung (#3926) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2d1). Alle Mails entstehen ueber den echten
``render_compare_email`` mit echten ``LocationResult``-Daten und dem echten
Katalog; geprueft wird mit dem echten Validator gegen die gerenderte Mail.

Vorlage "allgemein" (Preset ohne Ampel): Nullgrad- und Schneefallgrenze unten
gelb +300 / orange 0 / rot -300 relativ zur Ortshoehe. Bei 1800 m also gelb
<2100, orange <1800, rot <1500; bei 2400 m gelb <2700, orange <2400, rot <2100.
Erwartete Texte stehen von Hand im Test.

Der Validator prueft bis #3926 zusaetzlich die relative Altform („−50 m unter
Ortshöhe (1750 m)" bzw. den Hinweis „keine Höhe bekannt"). Der Renderer erzeugt
sie nicht mehr; ``_altform`` setzt sie von Hand in die echte Mail.

Schnittstelle des Validators fuer die Ortshoehen (S7b2d2):
- ``_soll_aus_konfiguration.lade_ortshoehen(pfad) -> {Ortsname: Hoehe}`` liest
  dieselbe Quelle wie ``lade_ortsnamen`` (Orts-Verzeichnis bzw. JSON von
  ``/api/locations``, Feld ``elevation_m``); Orte ohne Hoehe fehlen.
- Die Huelle ``{"preset": ..., "orte": {...}, "ortshoehen": {Name: Hoehe}}``
  traegt sie in ``validate_message``; ``main()`` fuellt sie aus ``--orte``.
- Ohne bekannte Hoehen: kein Befund an den relativen Zeilen, aber eine
  Warnung "nicht prüfbar" (``warnungen``), nie still.

Die Test-Konfiguration bildet genau die gerenderten Zeilen ab; die einzigen
Soll-Befunde ausserhalb der relativen Zeilen betreffen den Ausblick/die
Ortsabschnitte (die Test-Mail hat weder Stundenverlauf noch Ausblick) und
werden ausdruecklich herausgefiltert (``_FREMD_ERLAUBT``).

Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import email
import importlib.util
import json
import re
import sys
from html import unescape
from pathlib import Path

import pytest
from freezegun import freeze_time

import app.ampel
from tests.helpers.vergleichs_mail_fixture import JETZT_UTC
from tests.tdd.test_2799_s7a1_ampel_ableitung import ZELLE_BG
from tests.tdd.test_2799_s7b2d1_orte import (
    FZ_MILD_GELB_SCHARF_ORANGE,
    FZ_MILD_GRUEN_SCHARF_GELB,
    FZ_TIEF_2650_UM_14,
    LABEL,
    RELATIV,
    SL_POSITIV,
    _ampel_ort,
    _ergebnis,
    _klartext_zelle,
    _kompakt,
    _kompakt_zeile,
    _kompakt_zellen,
    _ohne_abstandstext,
    _ort,
    _sms,
    _sms_ortsteil,
    _telegram,
    _telegram_punkt,
    _token,
)

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
VALIDATOR = HOOKS / "email_spec_validator.py"

#: Uebersichtszeilen der Test-Mail (Renderer-Schluessel) und dieselben Zeilen
#: als Katalogschluessel der gespeicherten Auswahl (Soll des Validators).
ZEILEN = ["temp_max", "freezing_level", "snowfall_limit"]
AUSWAHL = ["temp_max_c", "freezing_level_m", "snowfall_limit_m"]
STUFE_AUS_BG = {bg: stufe for stufe, bg in ZELLE_BG.items()}
MINUS = "−"
#: Relative Altform (nur noch von Hand gesetzt): Hinweis beim Ort ohne Hoehe,
#: Zellen beim Ort auf 1800 m (Nullgradgrenze 1750 m, Schneefallgrenze 2280 m).
HINWEIS = {"de": "keine Höhe bekannt, nicht bewertet", "en": "no elevation known, not rated"}
ALTFORM = {
    ("de", "freezing_level"): f"{MINUS}50 m unter Ortshöhe (1750 m)",
    ("de", "snowfall_limit"): "+480 m über Ortshöhe (2280 m)",
    ("en", "freezing_level"): f"{MINUS}50 m below location elevation (1750 m)",
    ("en", "snowfall_limit"): "+480 m above location elevation (2280 m)",
}
#: Soll-Befunde, die nur am Testaufbau liegen (kein Stundenverlauf/Ausblick).
_FREMD_ERLAUBT = re.compile(r"Ausblick|Ortsabschnitte")
_NICHT_PRUEFBAR = re.compile(r"nicht pr(ü|ue)fbar", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Helfer: Rendern und Lesen
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _preset(orte, ampel: dict | None = None) -> dict:
    return {"id": "s7b2d2-preset", "name": "S7b2d2-Vergleich", "weekday": None,
            "schedule": "daily", "hourly_enabled": False, "morning_enabled": False,
            "location_ids": [o.location.id for o in orte],
            "display_config": {"active_metrics": list(AUSWAHL), "outlook_enabled": False,
                               **({} if ampel is None else {"ampel": ampel})}}


def _mail(*orte, lang: str = "de", ampel: dict | None = None) -> tuple[str, str]:
    """(HTML, Klartext) der Orts-Vergleich-Mail ueber den echten Renderer;
    ``ampel`` = gespeicherte Bewertung des Presets (ohne: Vorlage allgemein)."""
    from app.profile import ActivityProfile
    from output.renderers.comparison import render_compare_email

    with freeze_time(JETZT_UTC):
        return render_compare_email(
            _ergebnis(*orte), profile=ActivityProfile.WANDERN, enabled_metrics=list(ZEILEN),
            hourly_metrics=None, hourly_enabled=False, outlook_enabled=False,
            preset_name="S7b2d2-Vergleich", preset=_preset(orte, ampel), lang=lang)


def _text(inhalt: str) -> str:
    return unescape(re.sub(r"<[^>]+>", "", inhalt)).strip()


def _bg(attrs: str) -> str | None:
    m = re.search(r"background:([^;\"]+)", attrs)
    wert = m.group(1).strip().lower() if m else "transparent"
    return None if wert == "transparent" else wert


def _stufe(bg: str | None) -> str | None:
    """Stufe einer Zelltoenung (``None`` = ungetoent)."""
    return None if bg is None else STUFE_AUS_BG.get(bg, bg)


def _zeile_roh(html: str, label: str) -> tuple[str, list[tuple[str, str]]]:
    """(``<tr>``-Inhalt, [(Attribute, roher Zellinhalt) je Ort]) der Uebersichtszeile."""
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.DOTALL):
        tds = re.findall(r"<td\b([^>]*)>(.*?)</td>", tr, re.DOTALL)
        if tds and "text-align:left" in tds[0][0] and _text(tds[0][1]) == label:
            return tr, tds[1:]
    raise AssertionError(f"Vorbedingung: Übersichtszeile {label!r} im HTML")


def _zeile(html: str, lang: str, metrik: str) -> list[tuple[str, str | None]]:
    """[(Zelltext, Stufe der Toenung) je Ort] der Uebersichtszeile ``metrik``."""
    _tr, zellen = _zeile_roh(html, LABEL[(lang, metrik)])
    return [(_text(inhalt), _stufe(_bg(attrs))) for attrs, inhalt in zellen]


def _zelle_umschreiben(html: str, label: str, spalte: int, *, text=None, bg=None) -> str:
    """Schreibt genau eine Uebersichtszelle (Spalte ab 0) im Testspeicher um;
    die Zelle wird ueber ihre Position gefunden (Nachbarzellen koennen gleich
    aussehen)."""
    tr, zellen = _zeile_roh(html, label)
    attrs, inhalt = zellen[spalte]
    neu_attrs = attrs
    if bg is not None:
        neu_attrs, anzahl = re.subn(r"background:[^;\"]+", f"background:{bg}", attrs)
        assert anzahl == 1, "Testaufbau: genau ein Hintergrund je Zelle"
    neu_inhalt = inhalt if text is None else text
    td = list(re.finditer(r"<td\b[^>]*>.*?</td>", tr, re.DOTALL))[spalte + 1]
    neu_tr = f"{tr[:td.start()]}<td{neu_attrs}>{neu_inhalt}</td>{tr[td.end():]}"
    assert html.count(tr) == 1, "Testaufbau: Zeile eindeutig"
    return html.replace(tr, neu_tr)


def _altform(html: str, lang: str) -> str:
    """Mail von ``_zwei_orte`` mit der relativen Altform in beiden Zeilen:
    Innsbruck (1800 m) relativ, Nirgendwo (ohne Hoehe) mit Hinweis."""
    for metrik, stufe in (("freezing_level", "orange"), ("snowfall_limit", None)):
        label = LABEL[(lang, metrik)]
        html = _zelle_umschreiben(html, label, 0, text=ALTFORM[(lang, metrik)],
                                  bg=ZELLE_BG[stufe] if stufe else "transparent")
        html = _zelle_umschreiben(html, label, 1, text=HINWEIS[lang], bg="transparent")
        assert _zeile(html, lang, metrik) == [
            (ALTFORM[(lang, metrik)], stufe), (HINWEIS[lang], None)], "Testaufbau: Altform"
    return html


# ---------------------------------------------------------------------------
# Helfer: Validator
# ---------------------------------------------------------------------------

def _validator():
    """Frisch geladener Validator (liest den aktuellen ``AMPEL_LESER``)."""
    if str(HOOKS) not in sys.path:
        sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location("email_spec_validator_s7b2d2", str(VALIDATOR))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _msg(html: str, plain: str, lang: str):
    from output.channels.email import build_mime_message

    m = build_mime_message(subject="S7b2d2-Vergleich", body=html, from_addr="gregor@example.invalid",
                           to_header="gregor-test@henemm.com", reply_to=None, html=True,
                           plain_text_body=plain, mail_type="compare",
                           compare_hourly_enabled=False, lang=lang)
    return email.message_from_bytes(m.as_bytes())


def _soll_preset(orte) -> dict:
    """Preset fuer das Soll des Validators: kein Morgen-/Abend-Briefing, also
    kein Ausblick-Soll (die Test-Mail hat keinen Ausblick) -- so bleibt kein
    Befund, der nur am Testaufbau liegt, und Exit 0 ist aussagekraeftig."""
    return {**_preset(orte), "morning_time": "06:00:00", "morning_enabled": False,
            "evening_enabled": False}


def _konfig(orte, *, hoehen: bool = True) -> dict:
    k = {"preset": _soll_preset(orte), "orte": {o.location.id: o.location.name for o in orte}}
    if hoehen:
        k["ortshoehen"] = {o.location.name: o.location.elevation_m for o in orte
                           if o.location.elevation_m is not None}
    return k


def _pruefe(html: str, plain: str, lang: str, konfig: dict | None):
    v = _validator()
    warnungen: list[str] = []
    ok, fehler = v.validate_message(_msg(html, plain, lang), min_locations=1,
                                    warnungen=warnungen, konfig=konfig)
    return ok, fehler, warnungen


def _relativ(meldungen: list[str], lang: str) -> list[str]:
    """Meldungen zu den relativen Zeilen (Beschriftung oder Bezug)."""
    labels = [LABEL[(lang, m)] for m in RELATIV]
    return [f for f in meldungen
            if any(lab in f for lab in labels) or re.search(r"Bezug|Ortshöhe|elevation", f)]


def _fremd(fehler: list[str], lang: str) -> list[str]:
    rel = _relativ(fehler, lang)
    return [f for f in fehler if f not in rel and not _FREMD_ERLAUBT.search(f)]


# ---------------------------------------------------------------------------
# AC-3 Nullgradgrenze absolut, schaerfster Stundenwert, Toenung
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_html_nullgrad_absolut_de_en_schaerfster_wert_und_toenung(monkeypatch, lang):
    """Ort 1800 m. Tagesmittel 2361 m waere gruen, schaerfster Stundenwert
    2050 m ist gelb -> „2050 m", gelb getoent. Zweiter Ort: Tagesmittel 2017 m
    waere gelb, schaerfster 1750 m ist orange."""
    _aktiviert(monkeypatch)
    a = _ort("Innsbruck", 1800, fz=FZ_MILD_GRUEN_SCHARF_GELB, ort_id="s7b2d2-a")
    b = _ort("Hall", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-b")
    html, plain = _mail(a, b, lang=lang)
    assert _zeile(html, lang, "freezing_level") == [("2050 m", "yellow"), ("1750 m", "orange")]
    _ohne_abstandstext(unescape(html), plain)


# ---------------------------------------------------------------------------
# AC-2 Schneefallgrenze unter der Ortshoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_html_schneefallgrenze_absolut_unter_ortshoehe_orange(monkeypatch, lang):
    """AC-2: Schneefallgrenze 2280 m bei 2400 m -> genau „2280 m", orange
    getoent (bei 2400 m orange <2400), ohne Abstandstext."""
    _aktiviert(monkeypatch)
    ort = _ort("Obergurgl", 2400, sl=SL_POSITIV, ort_id="s7b2d2-og")
    html, plain = _mail(ort, lang=lang)
    assert _zeile(html, lang, "snowfall_limit") == [("2280 m", "orange")]
    _ohne_abstandstext(unescape(html), plain)


# ---------------------------------------------------------------------------
# AC-5 Ort ohne Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_html_ort_ohne_hoehe_tagesgrenze_ohne_toenung_de_en(monkeypatch, lang):
    """AC-5: Ort ohne ``elevation_m`` -> Tiefstwert des Tages in beiden
    Zeilen, keine Toenung, kein Hinweistext."""
    _aktiviert(monkeypatch)
    ort = _ort("Nirgendwo", None, fz=FZ_TIEF_2650_UM_14, ort_id="s7b2d2-x")
    html, plain = _mail(ort, lang=lang)
    assert _zeile(html, lang, "freezing_level") == [("2650 m", None)]
    assert _zeile(html, lang, "snowfall_limit") == [("2280 m", None)]
    _ohne_abstandstext(unescape(html), plain)


# ---------------------------------------------------------------------------
# AC-3 Orte und Nutzer beeinflussen sich nicht
# ---------------------------------------------------------------------------

def test_html_zwei_nutzer_gleiche_ortskennung_vermischen_sich_nicht(monkeypatch):
    """AC-3: zwei Nutzer mit derselben Ortskennung und verschiedener Hoehe,
    abwechselnd gerendert: gleiche Zahl, je Nutzer die eigene Stufe."""
    _aktiviert(monkeypatch)
    nutzer_a = _ort("Hof", 1800, ort_id="gemeinsam")
    nutzer_b = _ort("Hof", 2400, ort_id="gemeinsam")
    a1, b, a2 = (_mail(o)[0] for o in (nutzer_a, nutzer_b, nutzer_a))
    assert a1 == a2, "Render von Nutzer B veraendert Nutzer A nicht"
    assert _zeile(a1, "de", "freezing_level") == [("1750 m", "orange")]
    assert _zeile(b, "de", "freezing_level") == [("1750 m", "red")]


def test_html_zwei_orte_beeinflussen_sich_nicht(monkeypatch):
    """AC-3: je Ort die eigene Ampel mit Bezug. Innsbruck 1800 m (orange),
    Obergurgl 2400 m mit denselben Stundenwerten (gleiche Zahl, rot),
    Nirgendwo ohne Hoehe (Tiefstwert, ungetoent). Gegenprobe: umgekehrte
    Reihenfolge, gleiche Aussage je Ort."""
    _aktiviert(monkeypatch)
    a = _ort("Innsbruck", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-a")
    c = _ort("Obergurgl", 2400, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-c")
    x = _ort("Nirgendwo", None, fz=FZ_TIEF_2650_UM_14, ort_id="s7b2d2-x")
    soll = {"Innsbruck": ("1750 m", "orange"), "Obergurgl": ("1750 m", "red"),
            "Nirgendwo": ("2650 m", None)}
    for folge in ((a, c, x), (x, c, a)):
        html, _plain = _mail(*folge)
        ist = dict(zip([o.location.name for o in folge], _zeile(html, "de", "freezing_level")))
        assert ist == soll, [o.location.name for o in folge]


# ---------------------------------------------------------------------------
# AC-3 Text und Stufe aus demselben Treffer
# ---------------------------------------------------------------------------

def test_html_text_und_stufe_gleicher_treffer(monkeypatch):
    """Zwei orange Stunden (1790 m um 9, 1750 m um 11 Uhr) und Tagesmittel
    gelb: Text und Toenung vom schaerfsten Stundenwert (1750 m), nie aus einem
    anderen Treffer."""
    _aktiviert(monkeypatch)
    fz = FZ_MILD_GELB_SCHARF_ORANGE | {9: 1790}
    html, _plain = _mail(_ort("Innsbruck", 1800, fz=fz, ort_id="s7b2d2-a"))
    assert _zeile(html, "de", "freezing_level") == [("1750 m", "orange")]


# ---------------------------------------------------------------------------
# AC-4 Gruener Tag: alle Kanaele nennen den Tiefstwert der SMS
# ---------------------------------------------------------------------------

def test_gruener_tag_alle_kanaele_nennen_dieselbe_zahl(monkeypatch):
    """AC-4: Ort 1800 m, beide Grenzen meist 2600 m, um 10 Uhr 2280 m (alles
    gruen, gelb erst <2100). HTML, Klartext, Kompakt und Telegram nennen
    2280 m wie SMS und Premium-SMS, ohne Toenung und ohne Ampelpunkt."""
    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, fz=SL_POSITIV, sl=SL_POSITIV, ort_id="s7b2d2-alm")
    result = _ergebnis(ort)
    html, plain = _mail(ort)
    tg, kompakt = _telegram(result), _kompakt(result)
    for premium in (False, True):
        teil = _sms_ortsteil(_sms(result, premium=premium), 1)
        assert _token(teil, "FZ") == "FZ2280@10", teil
        assert _token(teil, "SL") == "SL2280", teil
    for metrik in RELATIV:
        assert _zeile(html, "de", metrik) == [("2280 m", None)], metrik
        assert _klartext_zelle(plain, "Alm", "de", metrik) == "2280 m", plain
        assert _telegram_punkt(tg, "Alm", f"{LABEL[('de', metrik)]} 2280 m") is None, tg
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Alm")) == ("2280 m", "2280 m"), kompakt


def test_gruener_tag_tagesgrenze_gerundet_in_allen_kanaelen(monkeypatch):
    """AC-4: Schneefallgrenze meist 2600 m, um 10 Uhr 2280,6 m (gruen bei
    1800 m): alle Kanaele runden auf 2281 m, keiner schneidet auf 2280 m ab."""
    _aktiviert(monkeypatch)
    ort = _ort("Alm", 1800, sl=SL_POSITIV | {10: 2280.6}, ort_id="s7b2d2-alm")
    result = _ergebnis(ort)
    html, plain = _mail(ort)
    for premium in (False, True):
        teil = _sms_ortsteil(_sms(result, premium=premium), 1)
        assert _token(teil, "SL") == "SL2281", teil
    assert _zeile(html, "de", "snowfall_limit") == [("2281 m", None)]
    assert _klartext_zelle(plain, "Alm", "de", "snowfall_limit") == "2281 m", plain
    tg, kompakt = _telegram(result), _kompakt(result)
    assert _telegram_punkt(tg, "Alm", "Schneefallgrenze 2281 m") is None, tg
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Alm"))[1] == "2281 m", kompakt


# ---------------------------------------------------------------------------
# AC-6 Vorlage Skitouren: hohe Grenze ist schlecht
# ---------------------------------------------------------------------------

def test_vorlage_skitouren_gelb_zaehlt_als_warnstufe(monkeypatch):
    """AC-6: schon gelb (bei 2400 m ab 2700 m) zeigt den schaerfsten Wert:
    2500 m, um 12 Uhr 2800 m -> 2800 m gelb, nicht der gruene Tiefstwert."""
    _aktiviert(monkeypatch)
    skitouren = {"template": "skitouren"}
    fz = {h: 2500 for h in range(8, 17)} | {12: 2800}
    ort = _ort("Grat", 2400, fz=fz, ort_id="s7b2d2-ski")
    result, preset = _ergebnis(ort), _preset([ort], skitouren)

    html, plain = _mail(ort, ampel=skitouren)
    assert _zeile(html, "de", "freezing_level") == [("2800 m", "yellow")]
    assert _klartext_zelle(plain, "Grat", "de", "freezing_level") == "2800 m"
    kompakt = _kompakt(result, preset=preset)
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Grat"))[0] == "2800 m", kompakt
    tg = _telegram(result, preset=preset)
    assert _telegram_punkt(tg, "Grat", "Nullgradgrenze 2800 m") == "🟡", tg
    for premium in (False, True):  # #3934: SMS nennt dieselbe Zahl
        teil = _sms_ortsteil(_sms(result, premium=premium, preset=preset), 1)
        assert _token(teil, "FZ") == "FZ2800@12", teil


@pytest.mark.parametrize("stunden, um", [((3300, 2800, 2500), 8), ((2500, 2800, 3300), 14)],
                         ids=["fallend", "steigend"])
def test_vorlage_skitouren_zeigt_hoechstwert_mit_dessen_stufe(monkeypatch, stunden, um):
    """AC-6: Skitouren bewertet die Nullgradgrenze oben (bei 2400 m gelb ab
    2700, orange ab 3200, rot ab 3900). Verlauf 3300/2800/2500 m -> 3300 m,
    orange, in Mail und Telegram, dieselbe Zahl in SMS und Premium-SMS (#3934);
    nie der gruene Tiefstwert 2500 m."""
    from output.renderers.email.compare_html import _bezug_zelle

    _aktiviert(monkeypatch)
    skitouren = {"template": "skitouren"}
    fz = {h: stunden[(h - 8) // 3] for h in range(8, 17)}
    ort = _ort("Grat", 2400, fz=fz, ort_id="s7b2d2-ski")
    result, preset = _ergebnis(ort), _preset([ort], skitouren)

    assert _bezug_zelle(ort, "freezing_level", "de", ampel=_ampel_ort(2400, preset)) == (
        "3300 m", "orange")
    html, plain = _mail(ort, ampel=skitouren)
    assert _zeile(html, "de", "freezing_level") == [("3300 m", "orange")]
    assert _klartext_zelle(plain, "Grat", "de", "freezing_level") == "3300 m"
    kompakt = _kompakt(result, preset=preset)
    assert _kompakt_zellen(_kompakt_zeile(kompakt, "Grat"))[0] == "3300 m", kompakt
    tg = _telegram(result, preset=preset)
    assert _telegram_punkt(tg, "Grat", "Nullgradgrenze 3300 m") == "🟠", tg
    for premium in (False, True):
        teil = _sms_ortsteil(_sms(result, premium=premium, preset=preset), 1)
        assert _token(teil, "FZ") == f"FZ3300@{um}", teil


# ---------------------------------------------------------------------------
# AC-7 Tageswert ohne Stundenwerte, kein Wert
# ---------------------------------------------------------------------------

def test_html_tageswert_ohne_stundenwerte_und_kein_wert(monkeypatch):
    """AC-7: ohne Stundenwerte der Tageswert 2050 m (gelb bei 1800 m); eine
    Schneefallgrenze nur mit Werten <= 0 sieht aus wie ein fehlender Wert."""
    _aktiviert(monkeypatch)
    null = {h: 0 for h in range(8, 17)} | {13: -50}
    ort = _ort("Alm", 1800, fz=None, sl=null, ort_id="s7b2d2-alm")
    fehlend = _ort("Alm", 1800, fz=None, sl=None, ort_id="s7b2d2-alm")
    ort.freezing_level_m = fehlend.freezing_level_m = 2050  # Engine-Tageswert
    html, html_fehlend = _mail(ort)[0], _mail(fehlend)[0]
    assert _zeile(html, "de", "freezing_level") == [("2050 m", "yellow")]
    zelle = _zeile(html, "de", "snowfall_limit")
    assert zelle == _zeile(html_fehlend, "de", "snowfall_limit") and zelle[0][1] is None, zelle
    assert not re.search(r"\d", zelle[0][0]), zelle


# ---------------------------------------------------------------------------
# AC-8 Validator akzeptiert die absolute Mail; relative Altform bis #3926
# ---------------------------------------------------------------------------

def _zwei_orte():
    return (_ort("Innsbruck", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-a"),
            _ort("Nirgendwo", None, fz=FZ_TIEF_2650_UM_14, ort_id="s7b2d2-x"))


def _absolute_mail(orte, lang: str) -> tuple[str, str]:
    """Echte aktive Mail von ``_zwei_orte``; Vorbedingung: absolute Zellen."""
    html, plain = _mail(*orte, lang=lang)
    assert _zeile(html, lang, "freezing_level") == [("1750 m", "orange"), ("2650 m", None)]
    assert _zeile(html, lang, "snowfall_limit") == [("2280 m", None), ("2280 m", None)]
    return html, plain


@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_akzeptiert_absolute_mail_de_en(monkeypatch, lang):
    """AC-8: echt gerenderte aktive Mail, je ein Ort mit und ohne Hoehe, mit
    Konfiguration und Ortshoehen, ohne Hoehen und ganz ohne Konfiguration:
    kein Befund und keine Warnung an beiden Zeilen, keine fremden Befunde."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _absolute_mail(orte, lang)
    for konfig in (_konfig(orte), _konfig(orte, hoehen=False), None):
        ok, fehler, warnungen = _pruefe(html, plain, lang, konfig)
        assert ok and fehler == [], fehler
        assert _relativ(warnungen, lang) == [], warnungen


@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_akzeptiert_relative_altform_de_en(monkeypatch, lang):
    """Altform bis #3926: Mail mit von Hand gesetzten relativen Zellen und
    Hinweiszellen + Konfiguration mit Ortshoehen -> kein Befund an
    Nullgrad-/Schneefallgrenze (Format, Bezug, Farbe), keine "nicht
    prüfbar"-Warnung, keine fremden Befunde. Ohne Konfiguration (nur Format)
    besteht die Mail ganz."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte, lang=lang)
    html = _altform(html, lang)

    _ok, fehler, warnungen = _pruefe(html, plain, lang, _konfig(orte))
    assert _relativ(fehler, lang) == [], fehler
    assert _fremd(fehler, lang) == [], fehler
    assert not [w for w in _relativ(warnungen, lang) if _NICHT_PRUEFBAR.search(w)], warnungen

    ok, fehler, _w = _pruefe(html, plain, lang, None)
    assert ok, fehler


def test_validator_liest_ortshoehen_aus_der_ortsquelle(tmp_path):
    """Ortshoehen kommen aus derselben Quelle wie die Ortsnamen
    (``/api/locations``-JSON bzw. Orts-Verzeichnis), nie aus der Mail; Ort
    ohne Hoehe fehlt."""
    soll_mod = _validator()._soll_modul()
    api = tmp_path / "locations.json"
    api.write_text(json.dumps([{"id": "a", "name": "Innsbruck", "elevation_m": 1800},
                               {"id": "x", "name": "Nirgendwo"}]), encoding="utf-8")
    assert soll_mod.lade_ortshoehen(api) == {"Innsbruck": 1800}
    ordner = tmp_path / "locations"
    ordner.mkdir()
    (ordner / "a.json").write_text(json.dumps({"id": "a", "name": "Innsbruck",
                                               "elevation_m": 1800.0}), encoding="utf-8")
    (ordner / "x.json").write_text(json.dumps({"id": "x", "name": "Nirgendwo",
                                               "elevation_m": None}), encoding="utf-8")
    assert soll_mod.lade_ortshoehen(ordner) == {"Innsbruck": 1800.0}


# ---------------------------------------------------------------------------
# Verfaelschte Altform (Pruefung bleibt bis #3926)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fall", ["falscher_bezug", "toenung_ohne_hoehe", "anderer_stundenwert"])
def test_validator_faengt_falschen_bezug_toenung_ohne_hoehe_falschen_stundenwert(monkeypatch, fall):
    """Je Verfaelschung der von Hand gesetzten Altform (im Testspeicher) genau
    der genannte Befund an der Zeile Nullgradgrenze:
    - falscher Bezug: "(1850 m)" statt "(1750 m)" -> Bezug 1900 m statt 1800 m;
    - Toenung beim Ort ohne Hoehe (orange auf dem Hinweis);
    - Text aus anderem Stundenwert (2050 m = gelb) bei oranger Toenung.
    Vorbedingung: die unverfaelschte Altform hat gar keinen Befund."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte)
    html = _altform(html, "de")
    label = LABEL[("de", "freezing_level")]
    ok, sauber, _w = _pruefe(html, plain, "de", _konfig(orte))
    assert ok, f"Vorbedingung: unverfaelschte Altform ohne Befund: {sauber}"

    if fall == "falscher_bezug":
        falsch = _zelle_umschreiben(html, label, 0,
                                    text=f"{MINUS}50 m unter Ortshöhe (1850 m)")
        muster = r"Bezug \d+ m .* statt Ortshöhe 1800 m"
    elif fall == "toenung_ohne_hoehe":
        falsch = _zelle_umschreiben(html, label, 1, bg=ZELLE_BG["orange"])
        muster = r"Hinweis .* getoent \(orange\) -- ohne Ortshöhe keine Tönung"
    else:
        falsch = _zelle_umschreiben(html, label, 0, text="+250 m über Ortshöhe (2050 m)")
        muster = r"Ampelfarbe orange statt yellow"
    assert falsch != html, "Testaufbau: Zelle verfälscht"
    ok, fehler, _w = _pruefe(falsch, plain, "de", _konfig(orte))
    treffer = [f for f in fehler if label in f and re.search(muster, f)]
    assert not ok and len(treffer) == 1, f"{fall}: keine passende Meldung {muster!r}: {fehler}"
    # Die anderen beiden Meldungsarten duerfen nicht die Ursache verdecken.
    andere = [f for f in fehler if label in f and f not in treffer]
    assert andere == [], f"{fall}: zusaetzliche Zeilenbefunde {andere}"


def _cli(monkeypatch, tmp_path, capsys, orte, plain: str, lang: str):
    """Echter Kommandozeilenweg des Validators (``main()`` im selben Prozess,
    damit der Aktivierungsschalter wirkt): ``lauf(html, konfig=True)`` ->
    (Exit-Code, Ausgabe), mit ``--konfig --orte`` oder ohne beide."""
    konfig = tmp_path / "konfig.json"
    konfig.write_text(json.dumps(_soll_preset(orte)), encoding="utf-8")
    ortsdatei = tmp_path / "locations.json"
    ortsdatei.write_text(json.dumps([{"id": o.location.id, "name": o.location.name,
                                      "elevation_m": o.location.elevation_m} for o in orte]),
                         encoding="utf-8")

    def lauf(mail_html: str, *, konfig_an: bool = True) -> tuple[int, str]:
        eml = tmp_path / "mail.eml"
        eml.write_bytes(_msg(mail_html, plain, lang).as_bytes())
        v = _validator()
        monkeypatch.setattr(v, "_write_validation_log", lambda **_kw: None)
        soll = ["--konfig", str(konfig), "--orte", str(ortsdatei)] if konfig_an else []
        monkeypatch.setattr(sys, "argv", ["email_spec_validator.py", "--eml", str(eml),
                                          *soll, "--min-locations", "1"])
        with pytest.raises(SystemExit) as ende:
            v.main()
        return ende.value.code, capsys.readouterr().out

    return lauf


@pytest.mark.parametrize("konfig_an", [True, False], ids=["mit_konfig", "ohne_konfig"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_cli_absolute_mail_exit_0(monkeypatch, tmp_path, capsys, lang, konfig_an):
    """AC-8 ueber den echten Kommandozeilenweg: die echte absolute Mail (je
    ein Ort mit und ohne Hoehe) liefert mit und ohne Konfiguration Exit 0,
    ohne Zeile zu Nullgrad- oder Schneefallgrenze."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _absolute_mail(orte, lang)
    code, ausgabe = _cli(monkeypatch, tmp_path, capsys, orte, plain, lang)(
        html, konfig_an=konfig_an)
    assert _relativ(ausgabe.splitlines(), lang) == [], ausgabe
    assert code == 0, f"Exit {code} statt 0 fuer die absolute Mail: {ausgabe}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_cli_orte_liefert_hoehen(monkeypatch, tmp_path, capsys, lang):
    """Altform bis #3926, Kommandozeilenweg mit ``--orte``: die von Hand
    gesetzte relative Form liefert Exit 0, der falsche Bezug Exit 1 mit
    Bezugsbefund (die Hoehe kommt also aus der Ortsquelle)."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte, lang=lang)
    html = _altform(html, lang)
    label = LABEL[(lang, "freezing_level")]
    lauf = _cli(monkeypatch, tmp_path, capsys, orte, plain, lang)

    code, sauber = lauf(html)
    assert [z for z in sauber.splitlines() if label in z] == [], sauber
    assert code == 0, f"Exit {code} statt 0 fuer die Altform: {sauber}"

    code, falsch = lauf(_zelle_umschreiben(html, label, 0, text=(
        f"{MINUS}50 m unter Ortshöhe (1850 m)" if lang == "de"
        else f"{MINUS}50 m below location elevation (1850 m)")))
    assert code == 1, (code, falsch)
    assert [z for z in falsch.splitlines() if label in z and "Bezug" in z], falsch


# ---------------------------------------------------------------------------
# Altform ohne Ortshoehen: nicht pruefbar, kein Fehlalarm
# ---------------------------------------------------------------------------

def test_validator_ohne_orte_nicht_pruefbar_kein_fehlalarm(monkeypatch):
    """Altform (von Hand gesetzt), Konfiguration ohne Ortshoehen -> kein
    Befund an den relativen Zeilen, aber Warnung "nicht prüfbar" mit
    Zeilennamen."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte)
    html = _altform(html, "de")
    _ok, fehler, warnungen = _pruefe(html, plain, "de", _konfig(orte, hoehen=False))
    assert _relativ(fehler, "de") == [], fehler
    hinweise = [w for w in _relativ(warnungen, "de") if _NICHT_PRUEFBAR.search(w)]
    assert hinweise, f"keine Warnung 'nicht prüfbar' zu den relativen Zeilen: {warnungen}"


# ---------------------------------------------------------------------------
# AC-1 Inaktiv byte-gleich, Validator gruen; AC-4 Kanal-Paritaet aktiv
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_inaktiv_html_byte_gleich_und_validator_exit_0(lang):
    """AC-9: ohne Aktivierung absolute Form ohne Toenung (Goldens decken die
    Byte-Gleichheit), Validator ohne Befund an den Zeilen, auch mit Hoehen;
    ohne Konfiguration besteht die Mail ganz."""
    orte = _zwei_orte()
    html, plain = _mail(*orte, lang=lang)
    for metrik in RELATIV:
        for text, stufe in _zeile(html, lang, metrik):
            assert re.fullmatch(r"\d+ m", text) and stufe is None, (metrik, text, stufe)
    _ok, fehler, _w = _pruefe(html, plain, lang, _konfig(orte))
    assert _relativ(fehler, lang) == [] and _fremd(fehler, lang) == [], fehler
    ok, fehler, _w = _pruefe(html, plain, lang, None)
    assert ok, fehler


def test_kanal_paritaet_html_stufe_gleich_klartext(monkeypatch):
    """Gesamt-AC-23: ein Helfer fuer alle Orte-Kanaele (#1170) --
    ``_bezug_zelle`` liegt in ``compare_html`` und ``comparison`` nutzt
    dasselbe Objekt; HTML-Zelle = (Text, Stufe) des Helfers, und der
    Klartext derselben Mail traegt denselben Text. SMS/Premium-SMS prueft
    ``test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle`` (#3766)."""
    from output.renderers import comparison
    from output.renderers.email import compare_html

    _aktiviert(monkeypatch)
    assert comparison._bezug_zelle is compare_html._bezug_zelle
    assert comparison._bezug_aktiv is compare_html._bezug_aktiv
    orte = _zwei_orte()
    html, plain = _mail(*orte)
    for metrik in RELATIV:
        erwartet = [compare_html._bezug_zelle(o, metrik, "de", ampel=_ampel_ort(o.location.elevation_m))
                    for o in orte]
        # Gruen bleibt in der Vergleichstabelle ungetoent (``_stufe`` -> None).
        assert _zeile(html, "de", metrik) == [(t, None if s == "green" else s)
                                              for t, s in erwartet], metrik
        for o, (text, _stufe_) in zip(orte, erwartet):
            assert _klartext_zelle(plain, o.location.name, "de", metrik) == text, plain


@pytest.mark.parametrize("premium", [False, True], ids=["sms", "premium_sms"])
def test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle(monkeypatch, premium):
    """AC-4/AC-5 (Gesamt-AC-23), SMS-Seite des Orts-Vergleichs: die SMS gibt
    Nullgrad- (``FZ``) und Schneefallgrenze (``SL``) seit #3924 absolut in
    ganzen Metern aus (``FZ1750@11``), mit und ohne Ortshoehe, ohne Stern.
    (a) Token von Hand (Vorlage allgemein, tief ist schlecht: Tiefstwert;
    Skitouren: ``test_vorlage_skitouren_*``); (b) Zahl der Helfer-Zelle
    ``_bezug_zelle`` = Zahl der SMS, fuer beide Grenzen, auch an gruenen Tagen
    (Kamm; SL bei Innsbruck); (c) Stufe der Zelle = Stufe der Ampel fuer diese
    Zahl, beim Ort ohne Hoehe keine."""
    from app.ampel import ampel_stufe
    from app.metric_catalog import get_metric
    from output.renderers.email.compare_html import _bezug_zelle
    from output.renderers.comparison import _RENDERER_TO_CATALOG_METRIC_ID

    _aktiviert(monkeypatch)
    orte = (*_zwei_orte(), _ort("Kamm", 1800, fz=SL_POSITIV, ort_id="s7b2d2-k"))
    sms = _sms(_ergebnis(*orte), premium=premium)
    kuerzel = {"freezing_level": "FZ", "snowfall_limit": "SL"}
    soll = [{"freezing_level": "FZ1750@11", "snowfall_limit": "SL2280"},
            {"freezing_level": "FZ2650@14", "snowfall_limit": "SL2280"},
            {"freezing_level": "FZ2280@10", "snowfall_limit": "SL2280"}]
    for nummer, ort in enumerate(orte, start=1):
        hoehe = ort.location.elevation_m
        ampel = _ampel_ort(hoehe)
        teil = _sms_ortsteil(sms, nummer)
        for metrik in RELATIV:
            token = _token(teil, kuerzel[metrik])
            assert token == soll[nummer - 1][metrik], (metrik, sms)
            text, stufe = _bezug_zelle(ort, metrik, "de", ampel=ampel)
            zahl = int(token[2:].partition("@")[0])
            assert text == f"{zahl} m", (metrik, token, text)
            if hoehe is None:
                assert stufe is None, (metrik, text, stufe)
                continue
            cid = _RENDERER_TO_CATALOG_METRIC_ID[metrik]
            assert get_metric(cid) is not None
            assert ampel_stufe(ampel, cid, zahl) == stufe, (metrik, token, text, stufe)
