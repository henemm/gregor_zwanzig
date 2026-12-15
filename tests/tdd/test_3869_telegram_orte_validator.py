"""#3869: Kanal-Validator Telegram, Orte -- Stundentabellen, Ausblick, Legende, "ohne Wert",
Auffaelliges sichtbar und Fortsetzung.

SPEC: docs/specs/modules/telegram_orte_nachpruefung_3869.md (B1 bis B9)

Pruefling: ``kanal_validator.py --kanal telegram --kontext vergleich`` als Unterprozess
(Aufruf wie ``test_3574_telegram_orte_validator.py``). Nachrichten aus dem ECHTEN
Versand-Einstieg (Helfer ``_3869_orte_telegram_helfer``), Konfiguration = das rohe Preset.
Jede Faelschung ist EINE gezielte Aenderung an der gueltigen Nachricht (die selbst besteht)
und muss mit ihrer eigenen Meldung durchfallen. Kein Mock()/patch().
"""
from __future__ import annotations

import pytest

from tests.tdd import _3869_orte_telegram_helfer as H
from tests.tdd._telegram_orte_fixtures import ALLE_PAARE
from tests.tdd.test_3571_kanal_validator import _bestanden, _mitschrift, _verstoss
from tests.tdd.test_3574_telegram_orte_validator import (
    BLOCK_AUF, BLOCK_ZU, HOOKS, _datei, _eintraege, _lade, _pruefe_orte,
)
from tests.tdd.test_3869_telegram_orte_nachpruefung import _gewitter

SPRACHEN = ["de", "en"]
NAME = "Nordheim"
#: Platz 1-7 (Temperatur max/min bis Wolken) und Platz 10 (Gewitter, gelb) sichtbar;
#: Luftfeuchte, Druck und Niederschlagsart (Platz 8, 9, 11) aufklappbar.
AUSWAHL = ["temperature", "wind", "gust", "rain_probability", "precipitation", "cloud_total",
           "humidity", "pressure", "thunder", "precip_type", "dewpoint", "visibility"]


def _abo(zeilen: list, orte: int = 1, **extra) -> dict:
    return H.abo(zeilen, location_ids=[f"ort-{i}" for i in range(orte)], **extra)


def _pruefe(tmp_path, roh: dict, msgs, lang: str = "de", namen: tuple = (NAME,), **kw):
    return _pruefe_orte(tmp_path, roh, msgs, lang=lang,
                        orte={f"ort-{i}": n for i, n in enumerate(namen)}, **kw)


def _basis(lang: str = "de") -> tuple[dict, list[str]]:
    """Zwei Stundentabellen, Gewittervermerke, Ausblick; Taupunkt fehlt heute, Druck im
    Ausblick, Sichtweite ueberall."""
    loc = H.ort(NAME, hourly=H.ohne(H.stunden(8, 10, je=lambda h: _gewitter()), "dewpoint", "visibility"),
                outlook=H.ohne(H.ausblick(je=lambda d, h: _gewitter()), "pressure", "visibility"))
    roh = _abo(AUSWAHL)
    return roh, H.telegram(roh, result=H.ergebnis(loc), lang=lang)


def _ersetze(text: str, *paare: tuple[str, str]) -> str:
    """Ersetzt jede Stelle genau einmal; eine fehlende Stelle ist ein Fehler des Tests."""
    for alt, neu in paare:
        assert text.count(alt) == 1, f"Vorbedingung: {alt!r} {text.count(alt)}-mal in\n{text}"
        text = text.replace(alt, neu)
    return text


@pytest.mark.parametrize("lang", SPRACHEN)
def test_basis_der_faelschungen_besteht(tmp_path, lang):
    """Vorbedingung aller Faelschungen: die unveraenderte Nachricht besteht und zeigt zwei
    Stundentabellen, je einen gebuendelten Vermerk und eine Zeile "ohne Wert"."""
    roh, msgs = _basis(lang)
    assert len(H.stundentabellen(msgs, lang)) == 2 and len(H.ausblicktabellen(msgs, lang)) == 1
    assert H.klartext(msgs[1]).count("↳") == 2
    assert H.block_zeilen(msgs[1])[-1] == {
        "de": "ohne Wert: Taupunkt (heute), Sichtweite, Luftdruck (Ausblick)",
        "en": "no value: Dew point (today), Visibility, Air pressure (outlook)"}[lang]
    _bestanden(_pruefe(tmp_path, roh, msgs, lang), _datei(msgs))


# ═══════════════════════════ Faelschungen der Ortsnachricht ══════════════════

VERMERK_H = "08–10 Uhr ↳ ⚡ leicht · CAPE"
VERMERK_T = "Mi–Fr ↳ ⚡ leicht · 4 Uhr · CAPE"
TAB2 = ("<pre>Zt CT HU   HP     TH    PT\n08 44 68 1009 leicht Regen\n09 47 69 1010 leicht Regen\n"
        "10 50 70 1011 leicht Regen</pre>")
OHNE_WERT = "ohne Wert: Taupunkt (heute), Sichtweite, Luftdruck (Ausblick)"

#: Fall -> (Ersetzungen in der Ortsnachricht, Meldung)
ORT_FAELSCHUNGEN = {
    # B1 Stundentabellen
    "spalte_gekappt": ([(TAB2, TAB2.replace("    PT", "").replace(" Regen", ""))],
                       "Kuerzel ['PT'] stehen in keiner Tabelle"),
    "hinweis_gekappter_spalten": ([(TAB2, TAB2 + "\n… +1 weitere Größe vollständig per E-Mail")],
                                  "unerwartete sichtbare Zeile '… +1 weitere Größe vollständig per E-Mail'"),
    "spalte_doppelt": ([("<pre>Zt CT HU", "<pre>Zt PR HU")], "Spalte(n) ['PR'] stehen doppelt"),
    "andere_stunden": ([("10 50 70 1011", "11 50 70 1011")], "Stundentabellen zeigen verschiedene Stunden"),
    "stunde_fehlt": ([("\n10 50 70 1011 leicht Regen", "")], "Stundentabellen zeigen verschiedene Stunden"),
    "stundenzeile_zu_breit": ([("08 3 19 39 29 0.2", "08 3 19 39 29" + " " * 17 + "0.2")],
                              "ist 33 Zeichen breit (hoechstens 32 Zeichen)"),
    "zelle_fehlt": ([("08 3 19 39 29 0.2", "08 3 19 39 29")], "hat 5 Zellen statt 6"),
    "grad_in_der_zelle": ([("08 3 19", "08 3° 19")], "'08 3° 19 39 29 0.2' traegt eine Einheit"),
    "prozent_in_der_zelle": ([("08 44 68", "08 44% 68")], "'08 44% 68 1009 leicht Regen' traegt eine Einheit"),
    "ohne_zeitspalte": ([("<pre>Zt CT HU", "<pre>WD CT HU")], "beginnt mit 'WD' statt der Zeitspalte 'Zt'"),
    "unbekanntes_kuerzel": ([("<pre>Zt CT HU", "<pre>Zt XX HU")], "unbekanntes Kuerzel 'XX'"),
    "zeitspalte_fremdsprache": ([("<pre>Zt CT HU", "<pre>Hr CT HU")], "beginnt mit 'Hr' statt der Zeitspalte"),
    # B2/B4 Ausblick
    "ausblick_zeile_zu_breit": ([("Wind km/h       33", "Wind km/h          33")],
                                "Zeichen breit (hoechstens 32 Zeichen)"),
    "ausblick_ueberschrift_nicht_fett": ([("<b>3-Tages-Ausblick</b>", "3-Tages-Ausblick")],
                                         "Ueberschrift '3-Tages-Ausblick' ist nicht fett"),
    # B5 Vermerke
    "stundenvermerk_nicht_gebuendelt": ([(VERMERK_H, "08 Uhr ↳ ⚡ leicht · CAPE\n09–10 Uhr ↳ ⚡ leicht · CAPE")],
                                        "Vermerk '↳ ⚡ leicht · CAPE' steht 2-mal statt gebuendelt"),
    "tagesvermerk_nicht_gebuendelt": ([(VERMERK_T, "Mi ↳ ⚡ leicht · 4 Uhr · CAPE\nDo–Fr ↳ ⚡ leicht · 4 Uhr · CAPE")],
                                      "Vermerk '↳ ⚡ leicht · 4 Uhr · CAPE' steht 2-mal statt gebuendelt"),
    "stundenvermerk_fremdsprache": ([(VERMERK_H, "08:00–10:00 ↳ ⚡ leicht · CAPE")], "Sprache: Ort 'Nordheim', Vermerk"),
    # B6 "ohne Wert"
    "ohne_wert_zusatz_fehlt": ([("Taupunkt (heute)", "Taupunkt")], "'Taupunkt': der Ausblick zeigt einen Wert"),
    "ohne_wert_ausblick_statt_heute": ([("Taupunkt (heute)", "Taupunkt (Ausblick)")],
                                       "'Taupunkt (Ausblick)': der Ausblick zeigt einen Wert"),
    "ohne_wert_heute_zuviel": ([("Sichtweite", "Sichtweite (heute)")],
                               "'Sichtweite (heute)': im Ausblick steht kein Wert"),
    "ohne_wert_ausblick_zuviel": ([("Sichtweite", "Sichtweite (Ausblick)")],
                                  "'Sichtweite (Ausblick)': heute steht auch kein Wert"),
    "ohne_wert_hat_wert": ([("Luftdruck (Ausblick)", "Luftdruck")], "'Luftdruck' hat heute einen Wert"),
    "ohne_wert_doppelt": ([("Sichtweite", "Sichtweite, Sichtweite")], "'Sichtweite' steht doppelt"),
    "ohne_wert_nicht_gewaehlt": ([("Sichtweite", "Sichtweite, Nullgradgrenze")], "'Nullgradgrenze' ist nicht gewaehlt"),
    "ohne_wert_kurzname": ([("Sichtweite", "Sicht")], "'Sicht' ist kein Name einer Wettergroesse"),
    "ohne_wert_zweite_zeile": ([(OHNE_WERT, "ohne Wert: Taupunkt (heute), Sichtweite\nohne Wert: Luftdruck (Ausblick)")],
                               "ist die zweite Zeile 'ohne Wert' (eine je Ort)"),
    "ohne_wert_fremdsprache": ([(OHNE_WERT, "no value: Dew point (today), Visibility, Air pressure (outlook)")],
                               "Sprache: Ort 'Nordheim', Hinweis 'no value:"),
    "ohne_wert_fehlt": ([("\n" + OHNE_WERT, "")], "2 Zeile(n) fehlen ohne Hinweis"),
    # B9 Auffaelliges sichtbar
    "gelber_wert_aufklappbar": ([("\n🟡 ⚡ <b>Gewitter leicht · CAPE</b>", ""),
                                 ("Weitere Werte", "Weitere Werte\n🟡 ⚡ <b>Gewitter leicht · CAPE</b>")],
                                "Platz 10 ('Gewitter', mit Ampelpunkt) steht aufklappbar statt sichtbar"),
    "unauffaelliger_wert_sichtbar": ([("\n💧 Luftfeuchte Ø 69%", ""),
                                      ("<b>Stundenverlauf</b>", "💧 Luftfeuchte Ø 69%\n<b>Stundenverlauf</b>")],
                                     "Platz 8 ('Luftfeuchte Ø', ohne Ampelpunkt) steht sichtbar statt aufklappbar"),
}


@pytest.mark.parametrize("fall", ORT_FAELSCHUNGEN)
def test_faelschung_der_ortsnachricht_faellt_auf(tmp_path, fall):
    """Given die gueltige Nachricht mit EINER Faelschung / When geprueft / Then Exit 1 und
    die Meldung benennt genau diese Abweichung."""
    paare, meldung = ORT_FAELSCHUNGEN[fall]
    roh, msgs = _basis()
    _verstoss(_pruefe(tmp_path, roh, [msgs[0], _ersetze(msgs[1], *paare)]), nennt=(meldung,))


# ═══════════════════════════ Vollstaendigkeit gegen die Auswahl ══════════════


def _ohne_stelle(roh: dict, mid: str, stelle: str) -> dict:
    """Dieselbe Konfiguration, ``mid`` an ``stelle`` abgewaehlt."""
    import copy

    roh = copy.deepcopy(roh)
    next(z for z in roh["display_config"]["placements"]["rows"] if z["metric_id"] == mid)["places"][stelle] = False
    return roh


NICHT_IM_VERLAUF = "gewaehlt, aber nicht im Stundenverlauf: "


@pytest.mark.parametrize("lang,zeile,name", [
    ("de", "Wolken %        54     54     54\n", "Bewölkung"),
    ("en", "Cloud %       54    54    54\n", "Cloud cover")], ids=SPRACHEN)
def test_fehlende_ausblickzeile_ohne_nennung_faellt_auf(tmp_path, lang, zeile, name):
    """Eine fuer den Ausblick gewaehlte Groesse fehlt dort, ohne in "ohne Wert" zu stehen ->
    Exit 1. Gegenfall: dieselbe Nachricht, die Groesse ist fuer den Ausblick abgewaehlt."""
    roh, msgs = _basis(lang)
    gekuerzt = [msgs[0], _ersetze(msgs[1], (zeile, ""))]
    _verstoss(_pruefe(tmp_path / "a", roh, gekuerzt, lang),
              nennt=(f"im 3-Tages-Ausblick fehlen ohne Hinweis: {name}",))
    _bestanden(_pruefe(tmp_path / "b", _ohne_stelle(roh, "cloud_total", "outlook"), gekuerzt, lang),
               _datei(gekuerzt))


@pytest.mark.parametrize("lang,verlauf,ausblick", [
    ("de", "<b>Stundenverlauf</b>", "<b>3-Tages-Ausblick</b>"),
    ("en", "<b>Hourly view</b>", "<b>3-day outlook</b>")], ids=SPRACHEN)
def test_ganz_fehlender_stundenverlauf_faellt_auf(tmp_path, lang, verlauf, ausblick):
    """Stundenverlauf samt Legende entfernt -> Exit 1. Gegenfall: abgeschalteter
    Stundenverlauf (ohne die Zeile "ohne Wert", die sich auf ihn bezog) besteht."""
    roh = _abo(AUSWAHL[:6])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, hourly=H.stunden(8, 10))), lang=lang)
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    a, e = msgs[1].index(verlauf), msgs[1].index(ausblick)
    ohne = [msgs[0][:msgs[0].index("\n" + BLOCK_AUF)], msgs[1][:a] + msgs[1][e:]]
    _verstoss(_pruefe(tmp_path / "b", roh, ohne, lang), nennt=(NICHT_IM_VERLAUF,))
    _bestanden(_pruefe(tmp_path / "c", {**roh, "hourly_enabled": False}, ohne, lang), _datei(ohne))


def test_nicht_gewaehlte_stundenspalte_faellt_auf(tmp_path):
    """Die Nachricht zeigt die Luftfeuchte im Stundenverlauf, das Abo hat sie dort
    abgewaehlt -> Exit 1 (gueltig mit Auswahl: ``test_basis_der_faelschungen_besteht``)."""
    roh, msgs = _basis()
    _verstoss(_pruefe(tmp_path, _ohne_stelle(roh, "humidity", "hourly"), msgs),
              nennt=("Stundenverlauf zeigt nicht gewaehlte Groessen: Luftfeuchte",))


def test_stundenspalten_in_falscher_folge_fallen_auf(tmp_path):
    """Zwei Spalten in Tabelle UND Legende vertauscht (in sich stimmig) -> Exit 1."""
    roh, msgs = _basis()
    tab = _ersetze(TAB2, ("CT HU", "HU CT"), ("44 68", "68 44"), ("47 69", "69 47"), ("50 70", "70 50"))
    kopf = _ersetze(msgs[0], ("CT Wolken % · HU Luftfeuchte %", "HU Luftfeuchte % · CT Wolken %"))
    lauf = _pruefe(tmp_path, roh, [kopf, _ersetze(msgs[1], (TAB2, tab))])
    _verstoss(lauf, nennt=("Reihenfolge der Stundenspalten",))
    assert "Legende: Reihenfolge" not in lauf.ausgabe, lauf.ausgabe


@pytest.mark.parametrize("lang,name", [("de", "Tiefe Wolken"), ("en", "Low clouds")])
def test_einzeln_fehlende_stundenspalte_ist_nur_ein_hinweis(tmp_path, lang, name):
    """Echte Datenluecke: nur die Stundenwerte einer Groesse fehlen, der Tageswert steht da.
    Der Renderer nennt das nicht -> Exit 0 mit HINWEIS; ohne Luecke kein HINWEIS."""
    roh = _abo(["wind", "cloud_low"])
    for fall, stunden in (("luecke", H.ohne(H.stunden(), "cloud_low")), ("voll", H.stunden())):
        msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, hourly=stunden)), lang=lang)
        lauf = _pruefe(tmp_path / fall, roh, msgs, lang)
        _bestanden(lauf, _datei(msgs))
        assert (f"HINWEIS: Ort '{NAME}': {NICHT_IM_VERLAUF}{name}\n" in lauf.ausgabe) == (fall == "luecke"), (
            lauf.ausgabe)


REGEN = [(mid, lang) for mid in ("rain_probability", "precipitation") for lang in SPRACHEN]


@pytest.mark.parametrize("mid,lang", REGEN)
def test_regenzeile_ohne_einheit_zaehlt_als_gezeigt(tmp_path, mid, lang):
    """Regen auf Einfach (Ampelpunkte, Zeile heisst schlicht "Regen") fehlt heute: "(heute)"
    ist richtig -> Exit 0. Fehlt die Ausblickzeile wirklich -> Exit 1."""
    roh = _abo(["wind", H.zeile(mid, einfach=H.STELLEN)])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, hourly=H.ohne(H.stunden(8, 10), mid))), lang=lang)
    zeile = next(z for z in H.ausblicktabellen(msgs, lang)[0] if z.startswith(("Regen ", "Rain ")))
    assert not set("%m") & set(zeile) and {"de": "(heute)", "en": "(today)"}[lang] in msgs[1], msgs[1]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    ohne = [msgs[0], _ersetze(msgs[1], ("\n" + zeile, ""))]
    _verstoss(_pruefe(tmp_path / "b", roh, ohne, lang), nennt=("im Ausblick steht kein Wert",))


@pytest.mark.parametrize("mid,lang", REGEN)
def test_eine_regenzeile_ohne_einheit_bei_zwei_gewaehlten(tmp_path, mid, lang):
    """Beide Regengroessen gewaehlt, ``mid`` fehlt im Ausblick: die eine Zeile "Regen" ohne
    Einheit gehoert zur anderen, ``mid`` steht als "(Ausblick)" im Hinweis -> Exit 0.
    Fehlt die Regenzeile ganz -> Exit 1."""
    roh = _abo([H.zeile(m, einfach=H.STELLEN) for m in ("wind", "rain_probability", "precipitation")])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, outlook=H.ohne(H.ausblick(), mid))), lang=lang)
    regen = [z for z in H.ausblicktabellen(msgs, lang)[0] if z.startswith(("Regen ", "Rain "))]
    assert len(regen) == 1 and {"de": "(Ausblick)", "en": "(outlook)"}[lang] in msgs[1], msgs[1]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    ohne = [msgs[0], _ersetze(msgs[1], ("\n" + regen[0], ""))]
    _verstoss(_pruefe(tmp_path / "b", roh, ohne, lang), nennt=("im 3-Tages-Ausblick fehlen ohne Hinweis",))


def test_ohne_wert_ausblick_nur_fuer_gewaehlte_groessen(tmp_path):
    """"Luftdruck (Ausblick)", obwohl der Druck fuer den Ausblick abgewaehlt ist -> Exit 1
    (gueltig mit Auswahl: ``test_basis_der_faelschungen_besteht``)."""
    roh, msgs = _basis()
    _verstoss(_pruefe(tmp_path, _ohne_stelle(roh, "pressure", "outlook"), msgs),
              nennt=("'Luftdruck (Ausblick)': fuer den Ausblick nicht gewaehlt",))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_pruefer_fragt_den_katalog_nur_nach_vorhandenem(tmp_path, lang):
    """Die Ausgabe einer gueltigen Nachricht traegt keine Meldung ueber fehlende Texte."""
    roh, msgs = _basis(lang)
    assert "i18n missing" not in _pruefe(tmp_path, roh, msgs, lang).ausgabe


# ═══════════════════════════ Tabellen nur sichtbar, Platz 8 ══════════════════


def _in_den_block(nachricht: str, von: str, bis: str) -> str:
    """Verschiebt den sichtbaren Abschnitt ``von`` .. vor ``bis`` ans Ende des Blocks."""
    a, e = nachricht.index(von), nachricht.index(bis)
    assert a < e, nachricht
    ohne = nachricht[:a] + nachricht[e:]
    return ohne.replace(BLOCK_ZU, "\n" + nachricht[a:e].rstrip("\n") + BLOCK_ZU)


@pytest.mark.parametrize("was,von,bis,meldungen", [
    ("ausblick", "<b>3-Tages-Ausblick</b>", BLOCK_AUF, (
        "'3-Tages-Ausblick' steht im aufklappbaren Block statt sichtbar",
        "Tabelle im aufklappbaren Block", "3-Tages-Ausblick fehlt")),
    ("stundentabelle", "<pre>Zt CT", VERMERK_H, ("Tabelle im aufklappbaren Block",)),
], ids=["ausblick", "stundentabelle"])
def test_tabelle_im_aufklappbaren_block_faellt_auf(tmp_path, was, von, bis, meldungen):
    """B2: Ausblick bzw. Stundentabelle im aufklappbaren Block -> Exit 1; alle Meldungen."""
    roh, msgs = _basis()
    lauf = _pruefe(tmp_path, roh, [msgs[0], _in_den_block(msgs[1], von, bis)])
    for m in meldungen:
        _verstoss(lauf, nennt=(m,))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_platz_acht_ohne_ampelpunkt_sichtbar_faellt_auf(tmp_path, lang):
    """B9: Platz 8 ohne Ampelpunkt gehoert unter "Weitere Werte" (gueltig: er steht dort)."""
    roh = _abo(AUSWAHL[:7])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, hourly=H.stunden(8, 10))), lang=lang)
    kopf, titel, zeile8 = {
        "de": ("Weitere Werte", "<b>Stundenverlauf</b>", "💧 Luftfeuchte Ø 69%"),
        "en": ("More values", "<b>Hourly view</b>", "💧 Humidity Ø 69%")}[lang]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    hoch = _ersetze(msgs[1], (f"\n{BLOCK_AUF}{kopf}\n{zeile8}{BLOCK_ZU}", ""), (titel, f"{zeile8}\n{titel}"))
    _verstoss(_pruefe(tmp_path / "b", roh, [msgs[0], hoch], lang),
              nennt=(f"Platz 8 ('{zeile8[2:-4]}', ohne Ampelpunkt) steht sichtbar statt aufklappbar",))


# ═══════════════════════════ Faelschungen der Legende ════════════════════════

LEGENDE_FAELSCHUNGEN = {
    "kuerzel_fehlt": ([(" · G Böen km/h", "")], "Legende: Kuerzel ['G'] nicht erklaert"),
    "kuerzel_zuviel": ([("\nPT Niederschlagsart", "\nPT Niederschlagsart · UV UV-Index")],
                       "Legende: Kuerzel ['UV'] stehen in keiner Tabelle"),
    "kuerzel_doppelt": ([("\nPT Niederschlagsart", "\nPT Niederschlagsart · G Böen km/h")],
                        "Legende: Kuerzel ['G'] stehen doppelt"),
    "falscher_text": ([("G Böen km/h", "G Gewitter")], "Legende: 'G Gewitter' statt 'G Böen'"),
    "ein_eintrag_fremdsprache": ([("G Böen km/h", "G gusts km/h")], "Legende: 'G gusts km/h' statt 'G Böen'"),
    "folge": ([("T Temperatur °C · W Wind km/h", "W Wind km/h · T Temperatur °C")], "folgt nicht den Spalten"),
    "ampelzeile_fehlt": ([("\n🟢 unkritisch · 🟡 Achtung · 🟠 Warnung · 🔴 Gefahr", "")],
                         "statt '🟢 unkritisch · 🟡 Achtung · 🟠 Warnung · 🔴 Gefahr'"),
}


@pytest.mark.parametrize("fall", LEGENDE_FAELSCHUNGEN)
def test_faelschung_der_legende_faellt_auf(tmp_path, fall):
    """B5: Given die Legende mit EINER Faelschung / Then Exit 1 mit passender Meldung."""
    paare, meldung = LEGENDE_FAELSCHUNGEN[fall]
    roh, msgs = _basis()
    _verstoss(_pruefe(tmp_path, roh, [_ersetze(msgs[0], *paare), msgs[1]]), nennt=(meldung,))


def _genau_ein_verstoss(lauf, meldung: str) -> None:
    _verstoss(lauf, nennt=(meldung,))
    zeilen = [z for z in lauf.ausgabe.splitlines() if z.strip().startswith("- ")]
    assert len(zeilen) == 1 and meldung in zeilen[0], lauf.ausgabe


def test_legendenzeile_ueber_44_zeichen_faellt_auf(tmp_path):
    """B5: Inhalt und Folge der Legende stimmen, nur umbrochen ist sie bei 45 statt 44
    Zeichen -> Exit 1, allein wegen der Breite."""
    roh, msgs = _basis("en")
    breit = "T temperature °C · W wind km/h · G gusts km/h"
    assert len(breit) == 45
    kopf = _ersetze(msgs[0], ("T temperature °C · W wind km/h\nG gusts km/h · ", breit + "\n"))
    _genau_ein_verstoss(_pruefe(tmp_path, roh, [kopf, msgs[1]], "en"),
                        f"Legende: Zeile '{breit}' hat 45 Zeichen (hoechstens 44)")


def test_zwei_ausblick_tabellen_fallen_auf(tmp_path):
    """B2: alle Ausblickzeilen stehen da, aber auf zwei Tabellen mit eigenem Tageskopf
    verteilt -> Exit 1, allein wegen der Anzahl."""
    roh, msgs = _basis()
    kopf = "                Mi     Do     Fr\n"
    geteilt = _ersetze(msgs[1], ("\nRegen %  ", f"</pre>\n<pre>{kopf}Regen %  "))
    assert len(H.ausblicktabellen(geteilt)) == 2, geteilt
    _genau_ein_verstoss(_pruefe(tmp_path, roh, [msgs[0], geteilt]), "3-Tages-Ausblick mit 2 Tabellen statt einer")


@pytest.mark.parametrize("lang", SPRACHEN)
def test_legende_fehlt_oder_in_der_falschen_sprache(tmp_path, lang):
    """B5: keine Legende trotz Stundenverlauf bzw. die Legende der anderen Sprache -> Exit 1."""
    roh, msgs = _basis(lang)
    andere = _basis("en" if lang == "de" else "de")[1]
    sichtbar = msgs[0][:msgs[0].index("\n" + BLOCK_AUF)]
    _verstoss(_pruefe(tmp_path / "a", roh, [sichtbar, msgs[1]], lang),
              nennt=("Legende der Kuerzel im Kopf: 0 aufklappbare Bloecke statt einem",))
    fremd = sichtbar + andere[0][andere[0].index("\n" + BLOCK_AUF):]
    _verstoss(_pruefe(tmp_path / "b", roh, [fremd, msgs[1]], lang), nennt=("Sprache: Legende: Zeile",))


def test_legende_nur_mit_stundenverlauf(tmp_path):
    """B5: ohne Stundenverlauf (Schalter aus) besteht der Kopf ohne Legende; steht trotzdem
    eine da -> Exit 1."""
    roh = _abo(["wind", "gust"], hourly_enabled=False)
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME)))
    assert BLOCK_AUF not in msgs[0]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs), _datei(msgs))
    legende = _basis()[1][0]
    kopf = msgs[0] + legende[legende.index("\n" + BLOCK_AUF):]
    _verstoss(_pruefe(tmp_path / "b", roh, [kopf, msgs[1]]),
              nennt=("Legende steht im Kopf, obwohl kein Ort einen Stundenverlauf zeigt",))


# ═══════════════════════════ Ueberlaenge und Fortsetzung ═════════════════════

FORTSETZUNG = {"de": "(Fortsetzung)", "en": "(continued)"}


def _ueberlang(lang: str) -> tuple[dict, list[str]]:
    """Alle Groessen, 24 Stunden, zehn Warnungen am ersten Ort; dazu ein zweiter, kurzer Ort."""
    from tests.tdd.test_3869_telegram_orte_nachpruefung import _warnung

    roh = _abo(H.ALLE_STUNDEN + ["sunshine"], orte=2)
    loc = H.ort(NAME, hourly=H.stunden(0, 23, je=lambda h: _gewitter(hagel=h % 2 == 0)),
                official_alerts=[_warnung((13 + i, 10, 0), (15 + i, 12, 0)) for i in range(10)])
    msgs = H.telegram(roh, result=H.ergebnis(loc, H.ort("Waldhof", 1, hourly=H.stunden(8, 9))), lang=lang)
    assert [H.klartext(m).split("\n")[0] for m in msgs[1:]] == [
        f"📍 {NAME}", f"📍 {NAME} {FORTSETZUNG[lang]}", "📍 Waldhof"], "Vorbedingung: eine Fortsetzung"
    return roh, msgs


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ueberlaenge_mit_fortsetzung_besteht_und_ungeteilt_faellt_auf(tmp_path, lang):
    """AC-11: Nachricht + Fortsetzung bestehen; als EINE Nachricht ueber 4096 Zeichen, mit
    fehlender Fortsetzung oder mit Fortsetzungs-Kopf der anderen Sprache -> Exit 1."""
    roh, msgs = _ueberlang(lang)
    namen = (NAME, "Waldhof")
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang, namen), _datei(msgs))

    ganz = msgs[1] + "\n" + msgs[2].split("\n", 1)[1]
    _verstoss(_pruefe(tmp_path / "b", roh, [msgs[0], ganz, msgs[3]], lang, namen),
              nennt=(f"Nachricht hat {len(ganz.encode('utf-16-le')) // 2} Zeichen (hoechstens 4096)",))
    _verstoss(_pruefe(tmp_path / "c", roh, [msgs[0], msgs[1], msgs[3]], lang, namen),
              nennt=("fehlen ohne Hinweis",))
    fremd = _ersetze(msgs[2], (FORTSETZUNG[lang], FORTSETZUNG["en" if lang == "de" else "de"]))
    _verstoss(_pruefe(tmp_path / "d", roh, [msgs[0], msgs[1], fremd, msgs[3]], lang, namen),
              nennt=(f"Sprache: Ort '{NAME}', Fortsetzung",))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_parse_compare_telegram_liest_weitere_werte_und_fortsetzung(lang):
    """``parse_compare_telegram``: die Werte hinter dem Ausblick und in der Fortsetzung zaehlen
    zum Ort davor, in Folge der Auswahl; Ausblickzeilen zaehlen nie. Liste und Text gleich."""
    from i18n import t
    from tests.helpers.orte_telegram_text import orte_telegram_text

    parser = _lade("_kanal_parser_3869", HOOKS / "_kanal_parser.py")
    paar_zu_key = _lade("_telegram_pruefung_orte_3869", HOOKS / "_telegram_pruefung_orte.py").PAAR_ZU_KEY
    roh, msgs = _ueberlang(lang)
    auswahl = [z["metric_id"] for z in roh["display_config"]["placements"]["rows"]]
    folge = [paar_zu_key[p] for m in auswahl for p in ALLE_PAARE if p[0] == m]
    labels = sorted([(t(f"vergleich.zeile.{k}", lang), k) for k in folge], key=lambda p: -len(p[0]))
    orte = [NAME, "Waldhof"]
    ergebnis, hinweis = parser.parse_compare_telegram(msgs, orte, labels)
    assert hinweis is None and list(ergebnis) == orte
    for ort in orte:
        assert sorted(ergebnis[ort]) == sorted(folge), f"{ort}: {ergebnis[ort]}"
    assert ergebnis[NAME][:7] == folge[:7]
    assert parser.parse_compare_telegram(orte_telegram_text(msgs), orte, labels)[0] == ergebnis
    # Ohne die Fortsetzung fehlen genau deren Werte ("Weitere Werte", Folge der Auswahl).
    ohne = parser.parse_compare_telegram([msgs[0], msgs[1], msgs[3]], orte, labels)[0][NAME]
    fortsetzung = ergebnis[NAME][len(ohne):]
    assert fortsetzung and ergebnis[NAME][:len(ohne)] == ohne
    assert fortsetzung == [k for k in folge if k in fortsetzung]


# ═══════════════════════════ Gueltige Nachrichten ════════════════════════════


def _mischniederschlag(h: int) -> dict:
    from app.models import PrecipType

    return {"precip_type": PrecipType.MIXED}


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_gueltig_siebzehn_groessen_mit_windrichtung_gewitter_und_wortzelle(tmp_path, lang, einfach):
    """B1/B5: 17 Groessen im Stundenverlauf in mehreren Tabellen, Windrichtung in der
    Windzelle, "Mixed precipitation" als Wortzelle, Vermerke mit und ohne Hagel -> Exit 0."""
    roh = _abo([H.zeile(m, einfach=H.STELLEN if einfach else ()) for m in H.SIEBZEHN_STUNDEN])
    loc = H.ort(NAME, hourly=H.stunden(6, 23, je=lambda h: {
        **_mischniederschlag(h), **(_gewitter(hagel=h % 2 == 0) if h > 14 else {})}))
    msgs = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    tabs = H.stundentabellen(msgs, lang)
    assert len(tabs) >= 3 and sum(len(t[0].split()) - 1 for t in tabs) == 16, tabs
    assert any(("Mixed precipitation" if lang == "en" else "Regen/Schnee") in z or "misch" in z.lower()
               for t in tabs for z in t), tabs
    wind = next(H.lies_stunden(t)[1]["W"] for t in tabs if "W" in t[0].split())
    assert all(z.split()[-1].isalpha() or z[-1] in "NOSWE" for z in wind), wind
    _bestanden(_pruefe(tmp_path, roh, msgs, lang), _datei(msgs))


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("stunden", [True, False], ids=["mit_stundenverlauf", "ohne_stundenverlauf"])
def test_gueltig_vortag_zeile(tmp_path, lang, stunden):
    """Die Vortag-Zeile steht unter dem Stundenverlauf bzw. ohne ihn unter den Werten ->
    Exit 0; in der anderen Sprache -> Exit 1."""
    from tests.helpers.telegram_briefing_fixture import _day_comparison

    roh = _abo(["wind", "gust", "precipitation"], hourly_enabled=stunden)
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME)), vortag={"ort-0": _day_comparison()}, lang=lang)
    de, en = "Ggü. Vortag: ", "vs. yesterday: "
    vortag = [z for z in H.sichtbare_zeilen(msgs[1]) if z.startswith((de, en))]
    assert len(vortag) == 1, msgs[1]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    fremd = _ersetze(msgs[1], (de, en) if lang == "de" else (en, de))
    _verstoss(_pruefe(tmp_path / "b", roh, [msgs[0], fremd], lang), nennt=("Sprache: Ort 'Nordheim', '",))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_gueltig_nie_eingestellt(tmp_path, lang):
    """Nie eingestelltes Abo: alle Groessen; fehlende Tageswerte entfallen ohne Hinweis ->
    Exit 0. Nennt die Zeile "ohne Wert" trotzdem einen Tageswert -> Exit 1."""
    roh = _abo(["wind"])
    roh["display_config"] = {}
    loc = H.ort(NAME, hourly=H.ohne(H.stunden(), "visibility", "rain_probability"))
    msgs = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    assert {"de": "ohne Wert", "en": "no value"}[lang] not in msgs[1], msgs[1]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    i = msgs[1].rindex(BLOCK_ZU)
    mit = msgs[1][:i] + {"de": "\nohne Wert: Regenwahrscheinlichkeit (heute)",
                         "en": "\nno value: Rain probability (today)"}[lang] + msgs[1][i:]
    _verstoss(_pruefe(tmp_path / "b", roh, [msgs[0], mit], lang), nennt=("die Auswahl ist nie eingestellt",))


@pytest.mark.parametrize("lang,hinweis,falsch", [
    ("de", "ohne Wert: Böen (Ausblick)","ohne Wert: Taupunkt"),
    ("en", "no value: Wind gusts (outlook)", "no value: Dew point")], ids=SPRACHEN)
def test_nie_eingestellt_ohne_wert_nur_fuer_ausblickgroessen(tmp_path, lang, hinweis, falsch):
    """Nie eingestellt: eine Groesse des Ausblicks, die nur dort fehlt, ist zu Recht genannt ->
    Exit 0; eine, die der Ausblick gar nicht fuehrt, ohne Zusatz -> Exit 1."""
    roh = _abo(["wind"])
    roh["display_config"] = {}
    loc = H.ort(NAME, hourly=H.ohne(H.stunden(), "dewpoint"), outlook=H.ohne(H.ausblick(), "gust"))
    msgs = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    assert H.block_zeilen(msgs[1])[-1] == hinweis, msgs[1]
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    gefaelscht = [msgs[0], _ersetze(msgs[1], (hinweis, f"{hinweis}, {falsch.split(': ')[1]}"))]
    _verstoss(_pruefe(tmp_path / "b", roh, gefaelscht, lang), nennt=("fuer den Ausblick nicht gewaehlt",))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_gueltig_verschiedene_gewittervermerke(tmp_path, lang):
    """B5: zwei verschiedene Vermerke mit Stundenluecken stehen je einmal -> Exit 0."""
    roh = _abo(["wind", "thunder"])
    loc = H.ort(NAME, hourly=H.stunden(6, 23, je=lambda h: _gewitter(hagel=h in (9, 10, 14)) if h in (
        7, 9, 10, 14, 20) else {}),
        outlook=H.ausblick(je=lambda d, h: _gewitter() if d == 0 or (d == 1 and h >= 10) else {}))
    msgs = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    assert H.klartext(msgs[1]).count("↳") == 4, msgs[1]
    _bestanden(_pruefe(tmp_path, roh, msgs, lang), _datei(msgs))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_gueltig_ort_ohne_ausblickdaten(tmp_path, lang):
    """B2: ohne Ausblick-Daten steht der Zustandstext unter der Ueberschrift -> Exit 0;
    Ueberschrift ohne jeden Inhalt -> Exit 1."""
    roh = _abo(["wind", "gust"])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, outlook=[])), lang=lang)
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    ohne = msgs[1].rsplit("\n", 1)[0]
    assert ohne.endswith("</b>"), msgs[1]
    _verstoss(_pruefe(tmp_path / "b", roh, [msgs[0], ohne], lang), nennt=("3-Tages-Ausblick ohne Inhalt",))


@pytest.mark.parametrize("lang,text", [("de", "keine Werte"), ("en", "no values")])
def test_gueltig_ausblick_ganz_ohne_werte(tmp_path, lang, text):
    """Alle Ausblick-Groessen ohne Wert: "keine Werte" unter der Ueberschrift, die Namen im
    Block -> Exit 0; Leerzeile statt des Textes -> Exit 1."""
    roh = _abo([H.zeile("wind", outlook=False), H.zeile("visibility")])
    loc = H.ort(NAME, outlook=H.ohne(H.ausblick(), "visibility"))
    msgs = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    _bestanden(_pruefe(tmp_path / "a", roh, msgs, lang), _datei(msgs))
    leer = [msgs[0], _ersetze(msgs[1], (f"</b>\n{text}\n", "</b>\n\n"))]
    _verstoss(_pruefe(tmp_path / "b", roh, leer, lang), nennt=("3-Tages-Ausblick ohne Inhalt",))


def test_zwei_nutzer_je_gegen_die_eigene_konfiguration(tmp_path):
    """Zwei Nutzer mit verschiedener Auswahl in EINER Mitschrift: jeder besteht gegen sein
    eigenes Abo; die Nachricht des anderen faellt dort durch."""
    abos = {"u-eins": _abo(["wind", "gust", "uv_index"]), "u-zwei": _abo(["dewpoint", "humidity"])}
    texte = {u: H.telegram(roh, result=H.ergebnis(H.ort(NAME))) for u, roh in abos.items()}
    m = _mitschrift(tmp_path / "m.jsonl", [e for u, msgs in texte.items() for e in _eintraege(msgs, user_id=u)])

    def lauf(wer, konfig):
        return _pruefe(tmp_path / f"{wer}-{konfig}", abos[konfig], None, extra=[
            "--mitschrift", str(m), "--seit", "2026-11-29T10:00:00+00:00", "--user-id", wer])

    for u in abos:
        _bestanden(lauf(u, u), _datei(texte[u]))
    _verstoss(lauf("u-eins", "u-zwei"), nennt=("nicht gewaehlte Zeile 'Wind'",))
    _verstoss(lauf("u-zwei", "u-eins"), nennt=("nicht gewaehlte Zeile 'Taupunkt Ø'",))
