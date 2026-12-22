"""#2799 S7b2d2: HTML-Uebersicht der Orts-Vergleich-Mail zeigt Nullgrad- und
Schneefallgrenze relativ zur Ortshoehe; ``email_spec_validator.py`` prueft das.

SPEC: docs/specs/modules/feat_2799_s7b2d2_orte_html.md (AC-1 bis AC-9).
Kontext: docs/context/feat-2799-s7b2d2-orte-html.md.

Bis zur Aktivierung (S7b2f) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2d1). Alle Mails entstehen ueber den echten
``render_compare_email`` mit echten ``LocationResult``-Daten und dem echten
Katalog; geprueft wird mit dem echten Validator gegen die gerenderte Mail.

Vorlage "allgemein" (Preset ohne Ampel): Nullgrad- und Schneefallgrenze unten
gelb +300 / orange 0 / rot -300 relativ zur Ortshoehe. Bei 1800 m also gelb
<2100, orange <1800, rot <1500; bei 2400 m gelb <2700, orange <2400, rot <2100.
Erwartete Texte stehen von Hand im Test.

Schnittstelle des Validators fuer die Ortshoehen (festgelegt in diesem RED):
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
    MINUS,
    RELATIV,
    SL_POSITIV,
    _ampel_ort,
    _ergebnis,
    _ort,
    _sms,
    _sms_ortsteil,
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
HINWEIS = {"de": "keine Höhe bekannt, nicht bewertet", "en": "no elevation known, not rated"}
#: Soll-Befunde, die nur am Testaufbau liegen (kein Stundenverlauf/Ausblick).
_FREMD_ERLAUBT = re.compile(r"Ausblick|Ortsabschnitte")
_NICHT_PRUEFBAR = re.compile(r"nicht pr(ü|ue)fbar", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Helfer: Rendern und Lesen
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _preset(orte) -> dict:
    return {"id": "s7b2d2-preset", "name": "S7b2d2-Vergleich", "weekday": None,
            "schedule": "daily", "hourly_enabled": False, "morning_enabled": False,
            "location_ids": [o.location.id for o in orte],
            "display_config": {"active_metrics": list(AUSWAHL), "outlook_enabled": False}}


def _mail(*orte, lang: str = "de") -> tuple[str, str]:
    """(HTML, Klartext) der Orts-Vergleich-Mail ueber den echten Renderer."""
    from app.profile import ActivityProfile
    from output.renderers.comparison import render_compare_email

    with freeze_time(JETZT_UTC):
        return render_compare_email(
            _ergebnis(*orte), profile=ActivityProfile.WANDERN, enabled_metrics=list(ZEILEN),
            hourly_metrics=None, hourly_enabled=False, outlook_enabled=False,
            preset_name="S7b2d2-Vergleich", preset=_preset(orte), lang=lang)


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
    """Verfaelscht genau eine Uebersichtszelle (Spalte ab 0) im Testspeicher."""
    tr, zellen = _zeile_roh(html, label)
    attrs, inhalt = zellen[spalte]
    neu_attrs = attrs if bg is None else re.sub(r"background:[^;\"]+", f"background:{bg}", attrs)
    neu_inhalt = inhalt if text is None else text
    alt_td, neu_td = f"{attrs}>{inhalt}</td>", f"{neu_attrs}>{neu_inhalt}</td>"
    assert tr.count(alt_td) == 1, "Testaufbau: Zelle eindeutig"
    neu_tr = tr.replace(alt_td, neu_td)
    assert neu_tr != tr and html.count(tr) == 1, "Testaufbau: Zelle verfälscht"
    return html.replace(tr, neu_tr)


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
# AC-1 Nullgradgrenze relativ, schaerfster Stundenwert, Toenung
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, gelb, orange", [
    ("de", "+250 m über Ortshöhe (2050 m)", f"{MINUS}50 m unter Ortshöhe (1750 m)"),
    ("en", "+250 m above location elevation (2050 m)",
     f"{MINUS}50 m below location elevation (1750 m)"),
])
def test_html_nullgrad_relativ_de_en_schaerfster_wert_und_toenung(monkeypatch, lang, gelb, orange):
    """AC-1: Ort 1800 m. Tagesmittel 2361 m waere gruen, schaerfster
    Stundenwert 2050 m gelb -> "+250 m über Ortshöhe (2050 m)", gelb getoent.
    Zweiter Ort (1750 m schaerfster, orange) mit U+2212.
    RED heute: absolute Zahl ohne Bezug, ungetoent."""
    _aktiviert(monkeypatch)
    a = _ort("Innsbruck", 1800, fz=FZ_MILD_GRUEN_SCHARF_GELB, ort_id="s7b2d2-a")
    b = _ort("Hall", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-b")
    html, _plain = _mail(a, b, lang=lang)
    assert _zeile(html, lang, "freezing_level") == [(gelb, "yellow"), (orange, "orange")]
    _tr, zellen = _zeile_roh(html, LABEL[(lang, "freezing_level")])
    assert MINUS in zellen[1][1], f"Minus nicht als U+2212 im HTML: {zellen[1][1]!r}"


# ---------------------------------------------------------------------------
# AC-2 Schneefallgrenze unter Ortshoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, text", [
    ("de", f"{MINUS}120 m unter Ortshöhe (2280 m)"),
    ("en", f"{MINUS}120 m below location elevation (2280 m)"),
])
def test_html_schneefallgrenze_relativ_unter_ortshoehe_u2212(monkeypatch, lang, text):
    """AC-2: Schneefallgrenze 2280 m bei 2400 m -> "−120 m unter Ortshöhe
    (2280 m)", orange (bei 2400 m orange <2400). RED heute: "2280 m"."""
    _aktiviert(monkeypatch)
    ort = _ort("Obergurgl", 2400, sl=SL_POSITIV, ort_id="s7b2d2-og")
    html, _plain = _mail(ort, lang=lang)
    assert _zeile(html, lang, "snowfall_limit") == [(text, "orange")]


# ---------------------------------------------------------------------------
# AC-3 Ort ohne Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_html_ort_ohne_hoehe_hinweis_ohne_toenung_de_en(monkeypatch, lang):
    """AC-3: Ort ohne ``elevation_m`` -> Hinweis in beiden Zeilen, keine
    Toenung. RED heute: absolute Zahl statt Hinweis."""
    _aktiviert(monkeypatch)
    ort = _ort("Nirgendwo", None, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-x")
    html, _plain = _mail(ort, lang=lang)
    for metrik in RELATIV:
        assert _zeile(html, lang, metrik) == [(HINWEIS[lang], None)], metrik


# ---------------------------------------------------------------------------
# AC-4 Zwei Orte beeinflussen sich nicht
# ---------------------------------------------------------------------------

def test_html_zwei_orte_beeinflussen_sich_nicht(monkeypatch):
    """AC-4: je Ort die eigene Ampel mit Bezug. Innsbruck 1800 m (orange,
    −50 m), Obergurgl 2400 m mit denselben Stundenwerten (rot, −650 m),
    Nirgendwo ohne Hoehe (Hinweis, ungetoent). Gegenprobe: umgekehrte
    Reihenfolge, gleiche Aussage je Ort. RED heute: absolute Zahlen."""
    _aktiviert(monkeypatch)
    a = _ort("Innsbruck", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-a")
    c = _ort("Obergurgl", 2400, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-c")
    x = _ort("Nirgendwo", None, fz=FZ_TIEF_2650_UM_14, ort_id="s7b2d2-x")
    soll = {"Innsbruck": (f"{MINUS}50 m unter Ortshöhe (1750 m)", "orange"),
            "Obergurgl": (f"{MINUS}650 m unter Ortshöhe (1750 m)", "red"),
            "Nirgendwo": (HINWEIS["de"], None)}
    for folge in ((a, c, x), (x, c, a)):
        html, _plain = _mail(*folge)
        ist = dict(zip([o.location.name for o in folge], _zeile(html, "de", "freezing_level")))
        assert ist == soll, [o.location.name for o in folge]


# ---------------------------------------------------------------------------
# AC-5 Escape, U+2212, Text und Stufe aus demselben Treffer
# ---------------------------------------------------------------------------

def test_html_text_escaped_und_text_stufe_gleicher_treffer(monkeypatch):
    """AC-5: (a) Katalogtext mit ``<``/``&`` erscheint escaped, U+2212 bleibt
    roh. (b) zwei orange Stunden (1790 m, 1750 m) und Tagesmittel gelb: Text
    und Toenung vom schaerfsten Stundenwert (1750 m), nie aus einem anderen
    Treffer. RED heute: absolute Zahl, ungetoent."""
    from i18n.catalog import get_catalog

    _aktiviert(monkeypatch)
    fz = FZ_MILD_GELB_SCHARF_ORANGE | {9: 1790}
    ort = _ort("Innsbruck", 1800, fz=fz, ort_id="s7b2d2-a")

    html, _plain = _mail(ort)
    assert _zeile(html, "de", "freezing_level") == [
        (f"{MINUS}50 m unter Ortshöhe (1750 m)", "orange")]

    monkeypatch.setitem(get_catalog().texte["de"], "geteilt.bezug.unter_ortshoehe",
                        "{rel} m <unter> & Ortshöhe ({abs} m)")
    html, _plain = _mail(ort)
    _tr, zellen = _zeile_roh(html, LABEL[("de", "freezing_level")])
    roh = zellen[0][1]
    assert "&lt;unter&gt; &amp; Ortshöhe" in roh, f"Text nicht HTML-escaped: {roh!r}"
    assert "<unter>" not in roh and f"{MINUS}50 m" in roh, roh


# ---------------------------------------------------------------------------
# AC-6 Validator akzeptiert die relative Form, prueft Bezug und Farbe
# ---------------------------------------------------------------------------

def _zwei_orte():
    return (_ort("Innsbruck", 1800, fz=FZ_MILD_GELB_SCHARF_ORANGE, ort_id="s7b2d2-a"),
            _ort("Nirgendwo", None, fz=FZ_TIEF_2650_UM_14, ort_id="s7b2d2-x"))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_akzeptiert_relative_form_exit_0_de_en(monkeypatch, lang):
    """AC-6: echt gerenderte aktive Mail + Konfiguration mit Ortshoehen ->
    kein Befund an Nullgrad-/Schneefallgrenze (Format, Bezug, Farbe), keine
    "nicht prüfbar"-Warnung, keine fremden Befunde. Ohne Konfiguration (nur
    Format) besteht die Mail ganz. RED heute: Format ``^\\d+ m$`` scheitert."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte, lang=lang)
    assert _zeile(html, lang, "freezing_level")[0][1] == "orange", "Vorbedingung: aktive Mail"

    _ok, fehler, warnungen = _pruefe(html, plain, lang, _konfig(orte))
    assert _relativ(fehler, lang) == [], fehler
    assert _fremd(fehler, lang) == [], fehler
    assert not [w for w in _relativ(warnungen, lang) if _NICHT_PRUEFBAR.search(w)], warnungen

    ok, fehler, _w = _pruefe(html, plain, lang, None)
    assert ok, fehler


def test_validator_liest_ortshoehen_aus_der_ortsquelle(tmp_path):
    """AC-6: Ortshoehen kommen aus derselben Quelle wie die Ortsnamen
    (``/api/locations``-JSON bzw. Orts-Verzeichnis), nie aus der Mail; Ort
    ohne Hoehe fehlt. RED heute: ``lade_ortshoehen`` fehlt."""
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
# AC-7 Verfaelschte Mails
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fall", ["falscher_bezug", "toenung_ohne_hoehe", "anderer_stundenwert"])
def test_validator_faengt_falschen_bezug_toenung_ohne_hoehe_falschen_stundenwert(monkeypatch, fall):
    """AC-7: je Verfaelschung (im Testspeicher) ein Befund an der Zeile
    Nullgradgrenze und Exit ungleich 0:
    - falscher Bezug: "(1850 m)" statt "(1750 m)" -> Bezug 1900 m statt 1800 m;
    - Toenung beim Ort ohne Hoehe (orange auf dem Hinweis);
    - Text aus anderem Stundenwert (2050 m = gelb) bei oranger Toenung.
    RED heute: der Validator kennt die relative Form nicht (kein spezifischer
    Befund, bzw. Format-Befund schon an der echten Mail)."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte)
    label = LABEL[("de", "freezing_level")]
    _ok, sauber, _w = _pruefe(html, plain, "de", _konfig(orte))
    assert _relativ(sauber, "de") == [], f"Vorbedingung: echte Mail ohne Befund: {sauber}"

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
    ok, fehler, _w = _pruefe(falsch, plain, "de", _konfig(orte))
    treffer = [f for f in fehler if label in f and re.search(muster, f)]
    assert not ok and len(treffer) == 1, f"{fall}: keine passende Meldung {muster!r}: {fehler}"
    # Die anderen beiden Meldungsarten duerfen nicht die Ursache verdecken.
    andere = [f for f in fehler if label in f and f not in treffer]
    assert andere == [], f"{fall}: zusaetzliche Zeilenbefunde {andere}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_validator_cli_orte_liefert_hoehen(monkeypatch, tmp_path, capsys, lang):
    """AC-6/AC-7 ueber den echten Kommandozeilenweg (``--eml --konfig
    --orte``, ``main()`` im selben Prozess, damit der Aktivierungsschalter
    wirkt): die echte aktive Mail liefert Exit 0, der falsche Bezug Exit 1 mit
    Bezugsbefund. RED heute: Format-Befund an der echten Mail."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte, lang=lang)
    assert _zeile(html, lang, "freezing_level")[0][1] == "orange", "Vorbedingung: aktive Mail"
    label = LABEL[(lang, "freezing_level")]
    konfig = tmp_path / "konfig.json"
    konfig.write_text(json.dumps(_soll_preset(orte)), encoding="utf-8")
    ortsdatei = tmp_path / "locations.json"
    ortsdatei.write_text(json.dumps([{"id": o.location.id, "name": o.location.name,
                                      "elevation_m": o.location.elevation_m} for o in orte]),
                         encoding="utf-8")

    def lauf(mail_html: str) -> tuple[int, str]:
        eml = tmp_path / "mail.eml"
        eml.write_bytes(_msg(mail_html, plain, lang).as_bytes())
        v = _validator()
        monkeypatch.setattr(v, "_write_validation_log", lambda **_kw: None)
        monkeypatch.setattr(sys, "argv", ["email_spec_validator.py", "--eml", str(eml),
                                          "--konfig", str(konfig), "--orte", str(ortsdatei),
                                          "--min-locations", "1"])
        with pytest.raises(SystemExit) as ende:
            v.main()
        return ende.value.code, capsys.readouterr().out

    code, sauber = lauf(html)
    assert [z for z in sauber.splitlines() if label in z] == [], sauber
    assert code == 0, f"Exit {code} statt 0 fuer die echte aktive Mail: {sauber}"

    code, falsch = lauf(_zelle_umschreiben(html, label, 0, text=(
        f"{MINUS}50 m unter Ortshöhe (1850 m)" if lang == "de"
        else f"{MINUS}50 m below location elevation (1850 m)")))
    assert code == 1, (code, falsch)
    assert [z for z in falsch.splitlines() if label in z and "Bezug" in z], falsch


# ---------------------------------------------------------------------------
# AC-8 Ohne Ortshoehen: nicht pruefbar, kein Fehlalarm
# ---------------------------------------------------------------------------

def test_validator_ohne_orte_nicht_pruefbar_kein_fehlalarm(monkeypatch):
    """AC-8: Konfiguration ohne Ortshoehen -> kein Befund an den relativen
    Zeilen, aber Warnung "nicht prüfbar" mit Zeilennamen. RED heute:
    Format-Befund ``^\\d+ m$``."""
    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    html, plain = _mail(*orte)
    _ok, fehler, warnungen = _pruefe(html, plain, "de", _konfig(orte, hoehen=False))
    assert _relativ(fehler, "de") == [], fehler
    hinweise = [w for w in _relativ(warnungen, "de") if _NICHT_PRUEFBAR.search(w)]
    assert hinweise, f"keine Warnung 'nicht prüfbar' zu den relativen Zeilen: {warnungen}"


# ---------------------------------------------------------------------------
# AC-9 Inaktiv byte-gleich, Validator gruen; Kanal-Paritaet aktiv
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
    """AC-9 (Gesamt-AC-23): ein Helfer fuer alle Orte-Kanaele (#1170) --
    ``_bezug_zelle`` liegt in ``compare_html`` und ``comparison`` nutzt
    dasselbe Objekt; HTML-Zelle = (Text, Stufe) des Helfers, und der
    Klartext derselben Mail traegt denselben Text. RED heute: Helfer nur in
    ``comparison``, HTML absolut. SMS/Premium-SMS prueft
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
        for text, _stufe_ in erwartet:
            assert text in plain, f"Klartext ohne {text!r}"


@pytest.mark.parametrize("premium", [False, True], ids=["sms", "premium_sms"])
def test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle(monkeypatch, premium):
    """AC-9 (Gesamt-AC-23), SMS-Seite des Orts-Vergleichs: die SMS gibt
    Nullgrad- (``FZ``) und Schneefallgrenze (``SL``) als ganze Meter relativ
    zur Ortshoehe mit ASCII-Vorzeichen aus (``FZ-50@11``, ``SL+0``), nicht als
    Text und nicht getoent. Pruefung gegen ``_bezug_zelle`` desselben Ortes:
    (a) relativer Wert der SMS = relativer Wert im Text der Helfer-Zelle,
    (b) die Stufe der Helfer-Zelle = Stufe, die die Ampel fuer den absoluten
    Wert der SMS (Ortshoehe + relativ) ergibt, (c) Ort ohne Hoehe: ``*`` statt
    Bezug, Helfer-Zelle = Hinweis ohne Stufe."""
    from app.ampel import ampel_stufe
    from app.metric_catalog import get_metric
    from output.renderers.email.compare_html import _bezug_zelle
    from output.renderers.comparison import _RENDERER_TO_CATALOG_METRIC_ID

    _aktiviert(monkeypatch)
    orte = _zwei_orte()
    sms = _sms(_ergebnis(*orte), premium=premium)
    kuerzel = {"freezing_level": "FZ", "snowfall_limit": "SL"}
    gesehen = 0
    for nummer, ort in enumerate(orte, start=1):
        hoehe = ort.location.elevation_m
        ampel = _ampel_ort(hoehe)
        teil = _sms_ortsteil(sms, nummer)
        for metrik in RELATIV:
            text, stufe = _bezug_zelle(ort, metrik, "de", ampel=ampel)
            if hoehe is None:
                assert text == HINWEIS["de"] and stufe is None, (metrik, text, stufe)
                assert re.fullmatch(rf"{kuerzel[metrik]}\d+\*(@\d+)?", _token(teil, kuerzel[metrik])), teil
                gesehen += 1
                continue
            if text is None:  # kein Wert: SMS gibt dann ebenfalls kein Token aus
                assert not re.search(rf"(?<!\S){kuerzel[metrik]}\S", teil), teil
                continue
            rel_text = int(re.match(r"([+\u2212])(\d+) m", text).group(2)) * (
                -1 if text.startswith(MINUS) else 1)
            token = re.fullmatch(rf"{kuerzel[metrik]}([+-]\d+)(@\d+)?", _token(teil, kuerzel[metrik]))
            assert token, (metrik, _token(teil, kuerzel[metrik]), teil)
            assert int(token.group(1)) == rel_text, (metrik, token.group(0), text)
            cid = _RENDERER_TO_CATALOG_METRIC_ID[metrik]
            assert get_metric(cid) is not None
            assert ampel_stufe(ampel, cid, hoehe + int(token.group(1))) == stufe, (
                metrik, token.group(0), text, stufe)
            gesehen += 1
    assert gesehen >= 3, f"zu wenige Kanal-Vergleiche ({gesehen}): {sms!r}"
