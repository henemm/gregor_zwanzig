"""TDD RED -- #3713 (Scheibe D aus #3710): Radar-Alarm im Telegram mit einem
Ereignis je Zeile; Reichweite, Unschaerfe, Nass-Zonen, Ausdehnung, Intensitaet und
Quelle im aufklappbaren Block.

SPEC: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md (AC-7, AC-8, AC-10, AC-11)

Nachweisform: echter Renderer ``render_telegram`` ueber die Golden-Faelle
(``regen_einzel``, ``regen_spaet``, ``regen_buendel``, ``nachtrag``) und die
Zusatzfaelle aus ``tests/tdd/_3713_alarm_fixture.py`` (laufender Regen,
Sonderzeichen im Buendel). Orakel: Metrik-Katalog (Symbol), festgehaltener
Vorher-Stand (Inhaltsgleichheit). Kein Mock()/patch().

Zielform (Spec Beispiele 7 und 8):

    <b>{Kopf}</b>
    [{Bezugszeile des Nachtrags}]
    {Symbol} <b>{Wetterwort}</b> {Wann}
    {EINZUG}{Ort/km} · {Beginn} · {Ende}
    <blockquote expandable>{Reichweite · … }\\nIntensität: …\\nQuelle: …</blockquote>
"""
from __future__ import annotations

import pytest

from tests.tdd._3710_steckbrief_helfer import html_fehler
from tests.tdd._3713_alarm_fixture import (
    EINZUG, SONDER, SONDER_2, block, ereignis_paare, esc, inhalts_tokens, klartext,
    sichtbar, sichtbare_zeilen, symbol, telegram, vorher, zeile2,
)

SPRACHEN = ("de", "en")
REGEN, GEWITTER = symbol("precipitation"), symbol("thunder")

EINZEL = {
    "de": dict(z1=f"{REGEN} <b>Regen</b> in 25 Min",
               z2="km 0-12 · 06:25 · Regen mindestens bis morgen 00:40",
               block=("Radar reicht bis 08:55", "Ortsangabe ab 07:30 unscharf",
                      "Nass km 2-4, km 9-11", "Ausdehnung unvollständig gemessen",
                      "Gewitter ungeprüft", "Starker Regen", "Quelle: Radar (DWD)")),
    "en": dict(z1=f"{REGEN} <b>Rain</b> in 25 min",
               z2="km 0-12 · 06:25 · rain until at least tomorrow 00:40",
               block=("radar covers until 08:55", "location is imprecise from 07:30",
                      "Wet km 2-4, km 9-11", "extent only partly measured",
                      "thunderstorm check not done", "Heavy rain", "Source: Radar (DWD)")),
}
SPAET = {
    "de": dict(z1=f"{GEWITTER} <b>Gewitter</b> ab Fr15:40",
               z2="Segment 2 · morgen 15:40 · letzter Regen gegen morgen 17:10",
               block=("Radar reicht bis 09:00", "Starker Hagel/Gewitter", "Quelle: Radar (DWD)")),
    "en": dict(z1=f"{GEWITTER} <b>Thunderstorm</b> from Fri15:40",
               z2="Segment 2 · tomorrow 15:40 · last rain around tomorrow 17:10",
               block=("radar covers until 09:00", "Heavy hail/thunderstorm",
                      "Source: Radar (DWD)")),
}
LAUFEND = {
    "de": dict(z1=f"{REGEN} <b>Regen</b> läuft bereits", ort="🏁 Ziel",
               ende="Regen mindestens bis 08:10", laeuft="läuft bereits",
               block=("Starker Regen", "Quelle: Radar (DWD)")),
    "en": dict(z1=f"{REGEN} <b>Rain</b> already ongoing", ort="🏁 Destination",
               ende="rain until at least 08:10", laeuft="already ongoing",
               block=("Heavy rain", "Source: Radar (DWD)")),
}
BUENDEL = {
    "de": dict(paare=[(f"{REGEN} <b>Regen</b> in 25 Min", "Innsbruck",
                       ("06:25", "letzter Regen gegen 07:40")),
                      (f"{GEWITTER} <b>Gewitter/Hagel</b> läuft bereits", "Lienz",
                       ("Regen mindestens bis 08:10",))],
               intens=(("Innsbruck", "Mäßiger Regen"), ("Lienz", "Gewitter")),
               quelle="Quelle: INCA, Radar (DWD)", laeuft="läuft bereits"),
    "en": dict(paare=[(f"{REGEN} <b>Rain</b> in 25 min", "Innsbruck",
                       ("06:25", "last rain around 07:40")),
                      (f"{GEWITTER} <b>Thunderstorm/hail</b> already ongoing", "Lienz",
                       ("rain until at least 08:10",))],
               intens=(("Innsbruck", "Moderate rain"), ("Lienz", "Thunderstorm")),
               quelle="Source: INCA, Radar (DWD)", laeuft="already ongoing"),
}
NACHTRAG = {
    "de": dict(bezug="Ergänzung zur amtlichen Warnung", z1=f"{REGEN} <b>Regen</b> in 25 Min",
               z2="🏁 Ziel · 06:25", block=("Starker Regen", "Quelle: Radar (DWD)")),
    "en": dict(bezug="Addendum to the official warning", z1=f"{REGEN} <b>Rain</b> in 25 min",
               z2="🏁 Destination · 06:25", block=("Heavy rain", "Source: Radar (DWD)")),
}


def _assert_im_block_nicht_sichtbar(text: str, teile) -> None:
    kb, offen = klartext(block(text)), klartext(sichtbar(text))
    for teil in teile:
        assert teil in kb, f"{teil!r} fehlt im aufklappbaren Block:\n{text}"
        assert teil not in offen, f"{teil!r} steht sichtbar statt im Block:\n{text}"


def _assert_nichts_faellt_weg(text: str, fall: str, lang: str) -> None:
    fehlt = inhalts_tokens(vorher(fall, lang)) - inhalts_tokens(text)
    assert not fehlt, f"Angaben fehlen gegenüber der bisherigen Nachricht: {sorted(fehlt)}\n{text}"


def _assert_kopf_unveraendert(text: str, fall: str, lang: str) -> None:
    assert sichtbare_zeilen(text)[0] == vorher(fall, lang).split("\n")[0], (
        "Kopfzeile bleibt wörtlich (Vorschau der Push-Benachrichtigung)")


# ═══ AC-7: Radar einzeln, spaet, laufend ══════════════════════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac7_regen_einzel_zweizeiler_und_details_im_block(lang):
    e = EINZEL[lang]
    text = telegram("regen_einzel", lang)
    _assert_kopf_unveraendert(text, "regen_einzel", lang)
    paare = ereignis_paare(text)
    assert len(paare) == 1, f"ein Zweizeiler erwartet:\n{text}"
    assert paare[0][0] == e["z1"], f"Zeile 1 falsch: {paare[0][0]!r}"
    assert zeile2(paare[0][1]) == e["z2"], f"Zeile 2 falsch: {paare[0][1]!r}"
    _assert_im_block_nicht_sichtbar(text, e["block"])
    assert klartext(text).count("Radar (DWD)") == 1, "Quelle genau einmal"
    assert "<i>" not in text, "Radar trägt wie bisher keine Stand-Zeile"
    _assert_nichts_faellt_weg(text, "regen_einzel", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac7_regen_spaet_gewitter_symbol_und_block(lang):
    e = SPAET[lang]
    text = telegram("regen_spaet", lang)
    _assert_kopf_unveraendert(text, "regen_spaet", lang)
    paare = ereignis_paare(text)
    assert [(z1, zeile2(z2)) for z1, z2 in paare] == [(e["z1"], e["z2"])], (
        f"Zweizeiler falsch:\n{text}")
    _assert_im_block_nicht_sichtbar(text, e["block"])
    _assert_nichts_faellt_weg(text, "regen_spaet", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac7_laufender_regen_laeuft_bereits_nur_einmal_in_den_ereigniszeilen(lang):
    e = LAUFEND[lang]
    text = telegram("regen_laufend", lang)
    paare = ereignis_paare(text)
    assert len(paare) == 1
    z1, z2 = paare[0]
    assert z1 == e["z1"], f"Zeile 1 falsch: {z1!r}"
    zwei = zeile2(z2)
    assert zwei.startswith(e["ort"] + " · ") and e["ende"] in zwei, f"Zeile 2 falsch: {zwei!r}"
    assert e["laeuft"] not in zwei, "„läuft bereits“ darf in Zeile 2 nicht wiederholt werden"
    ereignis = klartext("\n".join(paare[0]))
    assert ereignis.count(e["laeuft"]) == 1
    _assert_im_block_nicht_sichtbar(text, e["block"])
    _assert_nichts_faellt_weg(text, "regen_laufend", lang)


# ═══ AC-8: Buendel mehrerer Orte, Nachtrag ════════════════════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac8_buendel_je_ort_ein_zweizeiler_quelle_einmal(lang):
    b = BUENDEL[lang]
    text = telegram("regen_buendel", lang)
    _assert_kopf_unveraendert(text, "regen_buendel", lang)
    paare = ereignis_paare(text)
    assert len(paare) == len(b["paare"]), f"je Ort ein Zweizeiler erwartet:\n{text}"
    for (z1, z2), (soll1, ort, teile) in zip(paare, b["paare"]):
        assert z1 == soll1, f"{ort}: Zeile 1 falsch: {z1!r}"
        zwei = zeile2(z2)
        assert zwei.startswith(ort + " · "), f"{ort}: Ortsname vorn in Zeile 2 erwartet: {zwei!r}"
        pos = [zwei.find(t) for t in teile]
        assert all(p > 0 for p in pos) and pos == sorted(pos), f"{ort}: {teile} in {zwei!r}"
    assert klartext(text).count(b["quelle"]) == 1, "Quelle genau einmal"
    assert klartext(text).count(b["laeuft"]) == 1, "„läuft bereits“ genau einmal"
    kb = klartext(block(text))
    assert b["quelle"] in kb
    for ort, intensitaet in b["intens"]:
        assert any(ort in z and intensitaet in z for z in kb.split("\n")), (
            f"Intensität {intensitaet!r} von {ort} fehlt im Block: {kb!r}")
    _assert_nichts_faellt_weg(text, "regen_buendel", lang)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac8_nachtrag_bezugszeile_sichtbar_unter_dem_kopf(lang):
    n = NACHTRAG[lang]
    text = telegram("nachtrag", lang)
    _assert_kopf_unveraendert(text, "nachtrag", lang)
    assert sichtbare_zeilen(text)[1] == n["bezug"], (
        f"Bezugszeile muss direkt unter dem Kopf sichtbar bleiben:\n{text}")
    paare = ereignis_paare(text, vorspann=1)
    assert [(z1, zeile2(z2)) for z1, z2 in paare] == [(n["z1"], n["z2"])], f"\n{text}"
    _assert_im_block_nicht_sichtbar(text, n["block"])
    _assert_nichts_faellt_weg(text, "nachtrag", lang)


# ═══ AC-11: Sonderzeichen im Buendel (Zeile 2 und Block) ══════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac11_buendel_sonderzeichen_maskiert_in_zeile_2_und_block(lang):
    text = telegram("sonderzeichen_radar", lang)
    assert html_fehler(text) == [], f"ungültiges Telegram-HTML: {html_fehler(text)}\n{text}"
    paare = ereignis_paare(text)
    assert [z2.startswith(EINZUG + esc(o) + " · ") for (_, z2), o in
            zip(paare, (SONDER, SONDER_2))] == [True, True], f"Ortsnamen maskiert erwartet:\n{text}"
    kb = block(text)
    assert esc(SONDER) in kb and esc(SONDER_2) in kb, f"Ortsnamen maskiert im Block erwartet: {kb!r}"


# ═══ F002: Bezugszeile des Nachtrags maskiert (Einzel und Bündel) ═════════════

BEZUG_SONDER = "Ergänzung zur Warnung <b>Sturm & Hagel</b> von 05:40"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ["nachtrag", "regen_buendel"])
def test_ac11_nachtrag_bezugszeile_maskiert(fall, lang):
    """`addendum_reference` ist Klartext (trip_alert.py) und steht sichtbar
    direkt unter dem Kopf -- `<`, `>`, `&` maskiert, sonst lehnt Telegram das
    HTML ab und der Versand fällt auf Klartext zurück."""
    from dataclasses import replace

    from output.renderers.alert.render import render_telegram
    from tests.tdd._3713_alarm_fixture import nachricht

    msg = replace(nachricht(fall, lang), addendum_reference=BEZUG_SONDER)
    text = render_telegram(msg, lang=lang)
    assert html_fehler(text) == [], f"ungültiges Telegram-HTML: {html_fehler(text)}\n{text}"
    assert sichtbare_zeilen(text)[1] == esc(BEZUG_SONDER), (
        f"Bezugszeile maskiert direkt unter dem Kopf erwartet:\n{text}")
    assert klartext(sichtbare_zeilen(text)[1]) == BEZUG_SONDER, "ausgeschrieben, nichts verschluckt"
