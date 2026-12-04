"""TDD RED -- #3713 (Scheibe D aus #3710): Aenderungs-Alarm im Telegram mit einem
Ereignis je Zeile, Nebeninformation im aufklappbaren Block, Stand kursiv.

SPEC: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md
(AC-1 bis AC-6, AC-10, AC-11; Trip- und Orte-Kontext, DE und EN)

Nachweisform: echter Renderer ``render_telegram`` ueber die Faelle aus
``tests/helpers/alarm_fixture.py`` und ``tests/tdd/_3713_alarm_fixture.py``.
Orakel sind unabhaengig vom Pruefling: Metrik-Katalog (Symbol), der festgehaltene
Vorher-Stand (``tests/fixtures/alarm_3713_paritaet/referenz.json``) fuer die
Inhaltsgleichheit und die Stand-Zeile, der E-Mail-Klartext fuer den Ampel-
Farbsatz, der i18n-Katalog. Kein Mock()/patch().

Zielform (Spec "Zeilenform je Ereignis"):

    <b>{Kopf}</b>
    {Symbol} <b>{Name}</b> {alt} → <b>{neu}</b> {Pfeil}
    {EINZUG}{Ort/Segment} · {Zeitbezug}
    <blockquote expandable>{Schwelle · Änderung …, Stunden, <pre>…</pre>}</blockquote>
    <i>{Stand: … · verglichen mit …}</i>
"""
from __future__ import annotations

import re

import pytest

from i18n import t
from output.renderers.alert.render import render_email
from tests.tdd._3710_steckbrief_helfer import html_fehler
from tests.tdd._3713_alarm_fixture import (
    EINZUG, SONDER, SONDER_2, block, bloecke, ereignis_paare, esc, inhalts_tokens, klartext,
    nachricht, pre_bloecke, sichtbar, sichtbare_zeilen, symbol, telegram, vorher, zeile2,
)

SPRACHEN = ("de", "en")

#: Feste Texte je Sprache (aus der Vorher-Ausgabe derselben Faelle abgelesen).
WIND = {
    "de": dict(label="Böen", wo="Segment 3 · stärkste Stunde morgen 15:00",
               schwelle="Schwelle 20 km/h", aenderung="Änderung über",
               kopf_stunden="Stunden (vorher → jetzt)", betroffen="betroffen 13:00–18:00"),
    "en": dict(label="Gusts", wo="Segment 3 · peak hour tomorrow 15:00",
               schwelle="Threshold 20 km/h", aenderung="Change above",
               kopf_stunden="Hours (before → now)", betroffen="affected 13:00–18:00"),
}
STUNDENZEILEN = ("14:00 | 40 → 66", "15:00 | 45 → 72")

#: Mehrfach-Alarm (Golden ``abweichung_mehrfach``): Reihenfolge wie bisher.
MEHRFACH = {
    "de": [
        ("gust", "Böen", "45", "72 km/h", "↑", "Segment 3 · stärkste Stunde morgen 15:00"),
        ("thunder", "Gewitter", "leicht", "hoch", "↑", "Segment 3 · stärkste Stunde 17:00"),
        ("precipitation", "Niedersch", "4", "12,5 mm", "↑", "Segment 3 · mehr Regen als angekündigt"),
        ("freezing_level", "Nullgradgrenze", "2.400", "1.850 m", "↓",
         "Segment 4 · stärkste Stunde in 2 Tagen 09:00"),
        ("temperature", "Temp", "12", "10 °C", "↓", "🏁 Ziel · stärkste Stunde war vor 3 Tagen 12:00"),
    ],
    "en": [
        ("gust", "Gusts", "45", "72 km/h", "↑", "Segment 3 · peak hour tomorrow 15:00"),
        ("thunder", "Thunder", "light", "high", "↑", "Segment 3 · peak hour 17:00"),
        ("precipitation", "Precip", "4", "12.5 mm", "↑", "Segment 3 · more rain than forecast"),
        ("freezing_level", "Freezing lvl", "2,400", "1,850 m", "↓",
         "Segment 4 · peak hour in 2 days 09:00"),
        ("temperature", "Temp", "12", "10 °C", "↓",
         "🏁 Destination · peak hour was 3 days ago 12:00"),
    ],
}
HAGEL = {"de": "Hagel: ja", "en": "Hail: yes"}
VERSCHIEBUNG = {
    "de": ("Niedersch-Beginn", "14:00", "11:30", "2,5 h früher · Segment 3"),
    "en": ("Precip onset", "14:00", "11:30", "2.5 h earlier · Segment 3"),
}
VERGLEICH = {"de": "verglichen mit", "en": "compared with"}


def _wertzeile(sym: str, label: str, von: str, bis: str, pfeil: str) -> re.Pattern:
    """Zeile 1: ``{Symbol} <b>{Name}</b> {alt}[ Einheit] → <b>{neu}</b> {Pfeil}``.
    Offen gelassen (Spec-Beispiele unterscheiden sich): Einheit am alten Wert."""
    return re.compile(
        rf"^{re.escape(sym)} <b>{re.escape(label)}</b> {re.escape(von)}(?: \S+)? → "
        rf"<b>{re.escape(bis)}</b> {re.escape(pfeil)}")


def _stand_vorher(fall: str, lang: str) -> str:
    """Stand-Zeile der bisherigen Nachricht = deren letzte Zeile (unveraenderter Text)."""
    return vorher(fall, lang).split("\n")[-1]


def _assert_stand_kursiv(text: str, fall: str, lang: str) -> None:
    letzte = sichtbare_zeilen(text)[-1]
    erwartet = f"<i>{_stand_vorher(fall, lang)}</i>"
    assert letzte == erwartet, (
        f"letzte sichtbare Zeile muss die kursive Stand-Zeile sein:\n"
        f"  erwartet {erwartet!r}\n  ist      {letzte!r}\n{text}")


def _assert_nichts_faellt_weg(text: str, fall: str, lang: str) -> None:
    """AC-3 / ADR-0095: jede Angabe der bisherigen Nachricht steht in der neuen."""
    fehlt = inhalts_tokens(vorher(fall, lang)) - inhalts_tokens(text)
    assert not fehlt, f"Angaben fehlen gegenueber der bisherigen Nachricht: {sorted(fehlt)}\n{text}"


# ═══ AC-1: ein Ereignis, Trip ════════════════════════════════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac1_ein_ereignis_wertzeile_einzug_block_stand(lang):
    w = WIND[lang]
    text = telegram("abweichung_wind", lang)
    zeilen = sichtbare_zeilen(text)
    assert zeilen[0] == vorher("abweichung_wind", lang).split("\n")[0], "Kopfzeile bleibt wörtlich"

    paare = ereignis_paare(text)
    assert len(paare) == 1, f"genau ein Ereignis-Zweizeiler erwartet:\n{text}"
    z1, z2 = paare[0]
    assert _wertzeile(symbol("gust"), w["label"], "45", "72 km/h", "↑").match(z1), (
        f"Wertzeile falsch: {z1!r}")
    assert zeile2(z2) == w["wo"]

    _assert_stand_kursiv(text, "abweichung_wind", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac1_keine_schwellen_kette_mehr_sichtbar(lang):
    w = WIND[lang]
    text = telegram("abweichung_wind", lang)
    offen = klartext(sichtbar(text))
    for teil in (w["schwelle"], w["aenderung"], w["kopf_stunden"], *STUNDENZEILEN, w["betroffen"]):
        assert teil not in offen, f"{teil!r} steht sichtbar statt im aufklappbaren Block:\n{text}"
    b = klartext(block(text))
    assert f"{w['schwelle']} · {w['aenderung']}" in b, f"Schwellen-Satz fehlt im Block: {b!r}"


# ═══ AC-1/AC-3 Orte-Kontext: derselbe Baustein, Ortsname in Zeile 2 ══════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac1_orte_kontext_ortsname_in_zeile_2(lang):
    w = WIND[lang]
    text = telegram("orte_einzel", lang)
    paare = ereignis_paare(text)
    assert len(paare) == 1
    z1, z2 = paare[0]
    assert _wertzeile(symbol("gust"), w["label"], "45", "72 km/h", "↑").match(z1), z1
    assert zeile2(z2) == "Innsbruck · " + w["wo"].split(" · ", 1)[1]
    _assert_stand_kursiv(text, "orte_einzel", lang)
    assert w["schwelle"] in klartext(block(text))
    _assert_nichts_faellt_weg(text, "orte_einzel", lang)


# ═══ AC-2: mehrere Ereignisse, je zwei Zeilen, Reihenfolge wie bisher ═════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_mehrfach_je_ereignis_zwei_zeilen_in_reihenfolge(lang):
    text = telegram("abweichung_mehrfach", lang)
    paare = ereignis_paare(text)
    erwartet = MEHRFACH[lang]
    # 5 Ereignisse + Beginn-Verschiebung (AC-5) als eigener Zweizeiler
    assert len(paare) == len(erwartet) + 1, (
        f"{len(erwartet)} Ereignisse + 1 Beginn-Verschiebung erwartet, "
        f"{len(paare)} Zweizeiler gefunden:\n{text}")
    for (z1, z2), (mid, label, von, bis, pfeil, wo) in zip(paare, erwartet):
        assert _wertzeile(symbol(mid), label, von, bis, pfeil).match(z1), (
            f"{label}: Wertzeile falsch: {z1!r}")
        assert zeile2(z2) == wo, f"{label}: Zeile 2 falsch: {z2!r}"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_hagel_bleibt_an_der_gewitterzeile_und_keine_punktkette(lang):
    text = telegram("abweichung_mehrfach", lang)
    paare = ereignis_paare(text)
    labels = [e[1] for e in MEHRFACH[lang]]
    gewitter = [z1 for z1, _ in paare if f"<b>{labels[1]}</b>" in z1]
    assert len(gewitter) == 1 and gewitter[0].endswith(f" · {HAGEL[lang]}"), (
        f"Hagel-Aussage muss an Zeile 1 des Gewitters haengen: {gewitter!r}")
    for z in sichtbare_zeilen(text)[1:]:
        treffer = [lb for lb in labels if re.search(rf"(?<!\w){re.escape(lb)}(?![\w-])", klartext(z))]
        assert len(treffer) <= 1, f"Punkt-Kette mehrerer Ereignisse in einer Zeile: {z!r}"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_ac3_mehrfach_stunden_im_block_nichts_faellt_weg(lang):
    w = WIND[lang]
    text = telegram("abweichung_mehrfach", lang)
    b = block(text)
    assert w["kopf_stunden"] in klartext(b)
    pres = pre_bloecke(b)
    assert len(pres) == 1, f"genau eine Stundentabelle (nur Böen hat Stunden) erwartet: {b!r}"
    for z in STUNDENZEILEN:
        assert z in klartext(pres[0]), f"Stundenzeile {z!r} fehlt in der <pre>-Tabelle"
    assert w["betroffen"] in klartext(b)
    _assert_stand_kursiv(text, "abweichung_mehrfach", lang)
    _assert_nichts_faellt_weg(text, "abweichung_mehrfach", lang)


# ═══ AC-3: Stunden, Schwelle, Kappung vollstaendig in EINEM Block ═════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac3_alle_nebenangaben_in_genau_einem_block(lang):
    w = WIND[lang]
    text = telegram("abweichung_wind", lang)
    assert len(bloecke(text)) == 1, f"genau ein aufklappbarer Block erwartet:\n{text}"
    b = block(text)
    kb = klartext(b)
    for teil in (w["schwelle"], w["aenderung"], w["kopf_stunden"], w["betroffen"]):
        assert teil in kb, f"{teil!r} fehlt im aufklappbaren Block: {kb!r}"
    pres = pre_bloecke(b)
    assert len(pres) == 1, f"Stundenzeilen als EINE <pre>-Tabelle im Block erwartet: {b!r}"
    for z in STUNDENZEILEN:
        assert z in klartext(pres[0]), f"{z!r} fehlt in der Stundentabelle {pres[0]!r}"
    _assert_nichts_faellt_weg(text, "abweichung_wind", lang)


# ═══ AC-4: Ampel-Ereignis ═════════════════════════════════════════════════════

AMPEL = {"de": ("Böen", "gelb", "orange"), "en": ("Gusts", "yellow", "orange")}


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac4_ampel_zahlen_und_farbwort_sichtbar_farbsatz_im_block(lang):
    label, alt, neu = AMPEL[lang]
    text = telegram("ampel", lang)
    paare = ereignis_paare(text)
    assert len(paare) == 1
    z1, z2 = paare[0]
    assert _wertzeile(symbol("gust"), label, "40", "55 km/h", "↑").match(z1), z1
    assert z1.endswith(f" · {alt} → <b>{neu}</b>"), (
        f"Zeile 1 muss mit „{alt} → <b>{neu}</b>“ enden: {z1!r}")
    assert zeile2(z2) == WIND[lang]["wo"]

    # Orakel: der Farbsatz der E-Mail (Klartext), Zeichen fuer Zeichen.
    _html, plain = render_email(nachricht("ampel", lang), lang=lang)
    farbsatz = [z for z in plain.split("\n") if z.startswith(label) and alt in z and neu in z
                and "→" in z and "·" not in z]
    assert len(farbsatz) == 1, f"Farbsatz im E-Mail-Klartext nicht eindeutig: {plain!r}"
    assert farbsatz[0] in klartext(block(text)), (
        f"voller Farbsatz {farbsatz[0]!r} fehlt im aufklappbaren Block:\n{text}")
    assert farbsatz[0] not in klartext(sichtbar(text)), "Farbsatz gehört in den Block"
    _assert_stand_kursiv(text, "ampel", lang)


# ═══ AC-5: Beginn-Verschiebung als eigene Ereigniszeile ══════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac5_verschiebung_allein(lang):
    name, von, nach, wo = VERSCHIEBUNG[lang]
    text = telegram("verschiebung_allein", lang)
    assert sichtbare_zeilen(text)[0] == vorher("verschiebung_allein", lang).split("\n")[0], (
        "Kopfzeile der Beginn-Verschiebung bleibt wörtlich")
    paare = ereignis_paare(text)
    assert paare == [(f"⏱ <b>{esc(name)}</b> {von} → <b>{nach}</b>", EINZUG + esc(wo))], (
        f"Beginn-Verschiebung als Zweizeiler erwartet:\n{text}")
    _assert_nichts_faellt_weg(text, "verschiebung_allein", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac5_verschiebung_im_mehrfach_alarm(lang):
    name, von, nach, wo = VERSCHIEBUNG[lang]
    text = telegram("abweichung_mehrfach", lang)
    paare = ereignis_paare(text)
    assert paare[-1] == (f"⏱ <b>{esc(name)}</b> {von} → <b>{nach}</b>", EINZUG + esc(wo)), (
        f"Beginn-Verschiebung als letzter Zweizeiler erwartet: {paare[-1]!r}")
    alt = [z for z in vorher("abweichung_mehrfach", lang).split("\n") if z.startswith(name)]
    assert len(alt) == 1
    assert inhalts_tokens(alt[0]) <= inhalts_tokens("\n".join(paare[-1])), (
        "Angaben der bisherigen Verschiebungszeile müssen wörtlich erhalten bleiben")


# ═══ AC-6: Restmenge im Block, Nacht-Gewitter ohne „alt →“ ════════════════════

REST = {"de": ("Bis jetzt", "Ab jetzt"), "en": ("So far", "From now")}
NACHT = {"de": ("Gewitter", "hoch", "leicht", "Segment 2 · nachts ab 23:00"),
         "en": ("Thunder", "high", "light", "Segment 2 · at night from 23:00")}


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_restmenge_bis_jetzt_ab_jetzt_im_block(lang):
    text = telegram("restmenge", lang)
    alt = vorher("restmenge", lang).split("\n")
    for start in REST[lang]:
        zeile = [z for z in alt if z.startswith(start)]
        assert len(zeile) == 1, f"Vorher-Zeile {start!r} fehlt im Orakel"
        assert zeile[0] in klartext(block(text)), f"{zeile[0]!r} fehlt im Block:\n{text}"
        assert start not in klartext(sichtbar(text)), f"{start!r} gehört in den Block"
    paare = ereignis_paare(text)
    assert len(paare) == 1
    lbl = "Niedersch" if lang == "de" else "Precip"
    assert paare[0][0].startswith(f"{symbol('precipitation')} <b>{lbl}</b> "), paare[0][0]
    _assert_stand_kursiv(text, "restmenge", lang)
    _assert_nichts_faellt_weg(text, "restmenge", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_nacht_gewitter_ohne_alt_wert_und_ohne_vergleich(lang):
    label, stufe, alt_stufe, wo = NACHT[lang]
    text = telegram("nacht", lang)
    paare = ereignis_paare(text)
    assert len(paare) == 1, f"ein Zweizeiler erwartet:\n{text}"
    z1, z2 = paare[0]
    assert z1 == f"{symbol('thunder')} <b>{label}</b> <b>{stufe}</b>", (
        f"Nacht-Gewitter: Name und Stufe ohne „alt →“ erwartet: {z1!r}")
    assert zeile2(z2) == wo
    offen = klartext(sichtbar(text))
    assert alt_stufe not in offen and "→" not in klartext(z1)
    assert VERGLEICH[lang] not in klartext(text), "Nacht-Warnung trägt keinen Vergleichshinweis"
    _assert_stand_kursiv(text, "nacht", lang)
    # F005 / ADR-0095: der bisherige Schwellen-Satz samt Vorher-Stufe steht im
    # aufklappbaren Block, nichts fällt weg.
    assert f"{alt_stufe} ↑ {stufe}" in klartext(block(text)), text
    _assert_nichts_faellt_weg(text, "nacht", lang)


# ═══ AC-10: Englisch ══════════════════════════════════════════════════════════

_DEUTSCH = ("Stunden", "Schwelle", "Stand:", "Quelle", "Böen", "verglichen", "betroffen",
            "stärkste", "Änderung")


@pytest.mark.parametrize("fall", ["abweichung_wind", "abweichung_mehrfach", "ampel",
                                  "verschiebung_allein", "restmenge", "nacht"])
def test_ac10_englische_form_ohne_deutsche_reste(fall):
    text = telegram(fall, "en")
    ereignis_paare(text)  # neue Form auch in EN
    for wort in _DEUTSCH:
        assert wort not in klartext(text), f"{fall}: deutsches Wort {wort!r} in EN:\n{text}"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac10_neue_katalogschluessel_in_beiden_sprachen(lang):
    gekuerzt = t("alarm.telegram.stunden_gekuerzt", lang, n=7)
    assert gekuerzt != "alarm.telegram.stunden_gekuerzt" and "7" in gekuerzt, (
        f"Katalogschlüssel alarm.telegram.stunden_gekuerzt fehlt ({lang}): {gekuerzt!r}")


# ═══ AC-11: Sonderzeichen maskiert ════════════════════════════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac11_sonderzeichen_in_kopf_und_ereigniszeile_maskiert(lang):
    text = telegram("sonderzeichen", lang)
    assert html_fehler(text) == [], f"ungültiges Telegram-HTML: {html_fehler(text)}\n{text}"
    assert esc(SONDER) in sichtbare_zeilen(text)[0], "Name im Kopf maskiert erwartet"
    paare = ereignis_paare(text)
    assert len(paare) == 1
    assert paare[0][1].startswith(EINZUG + esc(SONDER) + " · "), (
        f"Ortsname maskiert in Zeile 2 erwartet: {paare[0][1]!r}")
    assert zeile2(paare[0][1]).startswith(SONDER + " · "), "ausgeschrieben, nichts verschluckt"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ["verschiebung_allein", "abweichung_mehrfach"])
def test_ac11_beginn_verschiebung_ortsname_maskiert(fall, lang):
    """F001: die Beginn-Verschiebung nennt ihren Ort in Zeile 2 -- mit `<`, `>`,
    `&` im Ortsnamen maskiert, allein und im Mehrfach-Alarm."""
    from dataclasses import replace

    from output.renderers.alert.render import render_telegram

    basis = nachricht(fall, lang)
    oe = replace(basis.onset_shift_events[0], location_label=SONDER_2)
    text = render_telegram(replace(basis, onset_shift_events=(oe,)), lang=lang)
    assert html_fehler(text) == [], f"ungültiges Telegram-HTML: {html_fehler(text)}\n{text}"
    name, von, nach, wo = VERSCHIEBUNG[lang]
    soll = (f"⏱ <b>{esc(name)}</b> {von} → <b>{nach}</b>",
            EINZUG + esc(wo.replace("Segment 3", SONDER_2)))
    assert ereignis_paare(text)[-1] == soll, f"Verschiebung mit maskiertem Ort erwartet:\n{text}"
    assert zeile2(soll[1]).endswith(" · " + SONDER_2), "ausgeschrieben, nichts verschluckt"


# ═══ F003: Ortsangabe je Ereignis im Mehrfach-Alarm (Orte-Kontext) ═════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_mehrfach_ort_je_ereignis_eigenes_label_vor_nachrichtenlabel(lang):
    """Zeile 2 nimmt `e.location_label or msg.location_label`: ein Ereignis mit
    eigenem Ortsnamen nennt diesen, eines ohne fällt auf den Namen der
    Nachricht zurück -- nie einen fremden Ort, nie `km …`."""
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage
    from output.renderers.alert.render import render_telegram
    from tests.helpers import alarm_fixture as af

    a = af._gust(location_label="Innsbruck", segment_id=None, stage_number=None)
    b = af._gust(metric_id="wind", value_from=20.0, value_to=55.0, location_label=None,
                 segment_id=None, stage_number=None, hours=(), hours_range=None)
    msg = AlertMessage(trip_short="Orte", stand_at="06:00", events=(a, b),
                       location_label="Lienz", ampel=resolve_ampel(None))
    orte = [zeile2(z2).split(" · ")[0] for _, z2 in ereignis_paare(render_telegram(msg, lang=lang))]
    assert sorted(orte) == ["Innsbruck", "Lienz"], orte

    zwei = AlertMessage(trip_short="Orte", stand_at="06:00",
                        events=(a, af._gust(location_label="Hall in Tirol", segment_id=None,
                                            stage_number=None, value_to=90.0)),
                        ampel=resolve_ampel(None))
    orte = [zeile2(z2).split(" · ")[0] for _, z2 in ereignis_paare(render_telegram(zwei, lang=lang))]
    assert sorted(orte) == ["Hall in Tirol", "Innsbruck"], orte
