"""Probewoche #4195: ein Text aus einem Guss, jedes Stück streng gegen seine Aussage geprüft;
gefühlte Temperaturen, höchstens ein Text je Tag und Ende nach sieben Texten.

Erfundene Wetterdaten."""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import probewoche_4195_vortag as probe  # noqa: E402
from probewoche_4195_text import aussagen, pruefe, schema, setze  # noqa: E402
from probewoche_4195_vortag import (  # noqa: E402
    ENDE,
    START,
    Ausfall,
    abendsprache,
    formuliere,
    rechne_probe,
    taetigkeit_von,
    tageslauf,
)


def _stunde(uhr, regen=0.0, boeen=20.0, gefuehlt=8.0, hell=1):
    return {"uhr": uhr, "temp_c": 14.0, "gefuehlt_c": gefuehlt, "regen_mm": regen, "regenrisiko_pct": 50,
            "wind_kmh": 15.0, "boeen_kmh": boeen, "wolken_pct": 90, "tageslicht": hell}


def _tag(stunden, temp_max=14.0):
    g = [z["gefuehlt_c"] for z in stunden]
    return {"temp_min": 5.0, "temp_max": temp_max, "gefuehlt_min": min(g), "gefuehlt_max": max(g),
            "regen_mm": sum(z["regen_mm"] for z in stunden), "wind_max": 15.0,
            "boeen_max": max(z["boeen_kmh"] for z in stunden), "sonne_h": 1.0, "wolken_pct": 90,
            "gewitter": "NONE"}


def _daten(heute, temp_max=14.0):
    gestern = [_stunde(u) for u in range(6, 24)]
    return {"zieltag": "2026-12-31", "jetzt": "06:15",
            "tag": {"gestern": _tag(gestern), "heute": _tag(heute, temp_max)},
            "stunden": {"gestern": gestern, "heute": heute}}


# Vormittags Regen, 16 bis 18 Uhr Sturm, 11 bis 13 und 20 bis 22 Uhr gleich ruhig; gefühlt kälter.
HEUTE = [_stunde(u, regen=2.0 if 7 <= u <= 9 else 0.3, boeen=60.0 if 16 <= u <= 18 else 40.0, gefuehlt=3.0)
         for u in range(6, 24)]
for _z in HEUTE:
    if _z["uhr"] in (11, 12, 13, 20, 21, 22):
        _z |= {"regen_mm": 0.0, "boeen_kmh": 26.0}
ERGEBNIS = rechne_probe(_daten(HEUTE), "rad")


def _text(*stuecke):
    """(Bezug, Text) …; None trennt die beiden Absätze."""
    i = stuecke.index(None)
    return {name: [{"bezug": b, "text": t} for b, t in teil]
            for name, teil in (("absatz_1", stuecke[:i]), ("absatz_2", stuecke[i + 1:]))}


GUT = _text(
    ("Wind", "Heute wird es deutlich windiger als gestern, die Böen erreichen 60 statt 20 km/h."),
    ("Regen", "Außerdem ist es nass statt trocken,"),
    ("Temperatur", "und es fühlt sich kälter an, mit höchstens 3 °C statt 8 °C."),
    ("bleibt", "Der Himmel bleibt grau."),
    None,
    ("regenverlauf", "Am Vormittag regnet es,"),
    ("beste_zeit", "am angenehmsten ist es von 11 bis 13 Uhr, dann bleibt es trocken und der Wind ist schwächer."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit kräftigen Böen am ungemütlichsten."),
)


def _mit(bezug, text, basis=None):
    """GUT (oder ``basis``) mit einem ausgetauschten Stück."""
    neu = copy.deepcopy(basis or GUT)
    treffer = [s for teil in neu.values() for s in teil if s["bezug"] == bezug]
    assert treffer, bezug
    treffer[0]["text"] = text
    return neu


def _ohne(bezug, basis=None):
    return {n: [s for s in teil if s["bezug"] != bezug] for n, teil in (basis or GUT).items()}


def _zeiten(e, name):
    return [(z["von_uhr"], z["bis_uhr"]) for z in e[name]["zeiten"]]


def test_fast_gleich_gute_zeiten_werden_beide_gerechnet():
    assert _zeiten(ERGEBNIS, "am_besten") == [(11, 13), (20, 22)]
    assert _zeiten(ERGEBNIS, "am_schlechtesten") == [(16, 18)]


def test_guter_text_geht_durch_und_ist_fliesstext():
    assert pruefe(GUT, ERGEBNIS) == []
    text = setze(GUT)
    assert text.count("\n\n") == 1 and "Außerdem ist es nass statt trocken, und es fühlt sich kälter an" in text
    assert not any(k in text for k in ("Wind:", "Heute:", "Am besten:", "Wie gestern:"))


def test_von_zwei_besten_zeiten_geht_nur_eine_an_das_modell():
    assert [(z["von_uhr"], z["bis_uhr"]) for z in aussagen(ERGEBNIS)[1]["beste_zeit"]] == [(11, 13)]


def test_angrenzende_fast_gleiche_zeiten_werden_eine():
    heute = [_stunde(u, regen=2.0, boeen=20.0 if 10 <= u <= 15 else 60.0) for u in range(6, 24)]
    assert _zeiten(rechne_probe(_daten(heute), "rad"), "am_besten") == [(10, 15)]


RUHIG = rechne_probe(_daten([_stunde(u) for u in range(6, 24)]), "rad")
RUHIG_GUT = _text(
    ("bleibt", "Heute ist es wieder trocken und bewölkt wie gestern, und es fühlt sich ähnlich kühl an."), None,
    ("gleichmaessig", "Über den Tag bleibt es ähnlich, keine Zeit ragt heraus."))


def test_gleichmaessiger_tag_nennt_keine_zeiten():
    assert RUHIG["am_besten"] is RUHIG["am_schlechtesten"] is None
    assert pruefe(RUHIG_GUT, RUHIG) == []
    assert pruefe(_mit("gleichmaessig", "Am besten ist es über den Tag ähnlich.", RUHIG_GUT), RUHIG)
    assert pruefe(_mit("bleibt", "Heute wird es windiger als gestern.", RUHIG_GUT), RUHIG)


def test_hauptgrund_ist_was_die_zeit_unterscheidet():
    assert ERGEBNIS["am_schlechtesten"]["zeiten"][0]["hauptgrund"] == {
        "grund": "Böen", "wert": 60, "einheit": "km/h"}


def test_dunkel_wird_nur_genannt_wenn_die_ganze_zeit_dunkel_ist():
    def dazu(dunkel_bis):
        heute = [_stunde(u, boeen=60.0 if u <= 9 else 20.0, hell=int(u > dunkel_bis)) for u in range(6, 24)]
        return rechne_probe(_daten(heute), "rad")["am_schlechtesten"]["zeiten"][0].get("dazu")
    assert dazu(9) == {"grund": "dunkel"}
    assert dazu(8) is None


def test_gemessene_temperatur_zaehlt_nirgends():
    # Gemessen 10 Grad kälter, gefühlt gleich: keine Änderung.
    e = rechne_probe(_daten([_stunde(u) for u in range(6, 24)], temp_max=4.0), "rad")
    assert e["bereiche"]["Temperatur"]["urteil"] == "wie gestern"
    assert ERGEBNIS["bereiche"]["Temperatur"]["urteil"] == "spürbar kälter"
    assert "14" not in json.dumps(ERGEBNIS["bereiche"]["Temperatur"])


@pytest.mark.parametrize("bezug, text", [
    # erster Absatz: Richtung, Tage vertauscht, falsche oder fremde Zahl
    ("Wind", "Heute wird es deutlich windiger als gestern, die Böen erreichen 20 statt 60 km/h."),
    ("Wind", "Heute wird es windiger, gestern waren es 60 km/h, heute sind es 20 km/h."),
    ("Wind", "Heute wird es windiger, die Böen steigen von 60 auf 20 km/h."),
    ("Wind", "Heute wird es windiger, mit 20 km/h heute und 60 km/h gestern."),
    ("Wind", "Heute wird es deutlich ruhiger als gestern, die Böen erreichen 60 statt 20 km/h."),
    ("Wind", "Gestern war es windiger."),
    ("Wind", "Heute wird es nicht windiger als gestern."),
    ("Wind", "Heute ist es windig wie gestern."),
    ("Wind", "Heute wird es windiger, die Böen erreichen 61 statt 20 km/h."),
    ("Wind", "Heute wird es windiger, die Böen erreichen 26 km/h."),              # Wert der besten Zeit
    ("Wind", "Wind: Heute wird es windiger."),                                     # Überschrift
    ("Wind", "Heute wird es windiger und auch trockener."),                        # fremdes Thema
    ("Wind", "Heute wird es dreimal so windig, also windiger."),
    ("Wind", "Heute wird es windiger, mit 60 km/h war es gestern ruppig."),
    ("Wind", "Heute wird es windiger, mit Böen über 60 km/h."),
    ("Wind", "Heute wird es windiger, aus Westen."),
    ("Regen", "Außerdem ist es trocken statt nass,"),
    ("Regen", "Gestern war es noch nasser,"),
    ("Regen", "Gestern war es nass,"),
    ("Regen", "Heute bleibt es trocken, gestern war Regen,"),
    ("Temperatur", "und es wird kälter, mit höchstens 3 °C statt 8 °C."),          # nicht als gefühlt benannt
    ("Temperatur", "und es fühlt sich kälter an, mit höchstens 14 °C."),           # gemessener Wert
    ("Temperatur", "und es fühlt sich kälter an, mit höchstens 8 °C statt 3 °C."),
    ("Temperatur", "und es fühlt sich milder an, mit höchstens 3 °C statt 8 °C."),
    ("Temperatur", "und es fühlt sich kälter an, bis 3 °C hinunter statt 8 °C."),  # es ist der Höchstwert
    ("bleibt", "Der Himmel bleibt klar."),
    ("bleibt", "Der Himmel bleibt grau und der Wind ruhig."),
    # Verlauf und Zeiten
    ("regenverlauf", "Am Vormittag bleibt es trocken,"),
    ("regenverlauf", "Am Abend bleibt es trocken, am Vormittag auch,"),
    ("regenverlauf", "Den ganzen Tag regnet es,"),
    ("regenverlauf", "Von 16 bis 18 Uhr regnet es,"),
    ("regenverlauf", "Am Nachmittag regnet es 2 mm,"),
    ("beste_zeit", "am angenehmsten ist es von 16 bis 18 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es von 20 bis 22 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es von 11 bis 13 Uhr mit Böen bis 60 km/h."),
    ("beste_zeit", "am ungemütlichsten ist es von 11 bis 13 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es nicht von 11 bis 13 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es vor der Zeit von 11 bis 13 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es ab 11 Uhr, dann ist der Wind schwächer."),
    ("beste_zeit", "am angenehmsten ist es von 11 bis 13 Uhr, dann regnet es kaum und der Wind ist schwächer."),
    ("schlechteste_zeit", "Von 11 bis 13 Uhr ist es mit kräftigen Böen am ungemütlichsten."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit kräftigen Böen am angenehmsten."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit Böen bis 26 km/h am ungemütlichsten."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es am ungemütlichsten."),         # Hauptgrund fehlt
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit Böen bis 60 km/h am ungemütlichsten."),  # 60 doppelt
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit kräftigen Böen am ungemütlichsten. Zieh dir eine Jacke an."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist der Wind am stärksten und es ist am ungemütlichsten."),
    ("schlechteste_zeit", "Von 16 bis 18 Uhr ist es mit kräftigen Böen, " + "sehr " * 20 + "am ungemütlichsten."),
])
def test_falsches_stueck_faellt_durch(bezug, text):
    assert pruefe(_mit(bezug, text), ERGEBNIS)


@pytest.mark.parametrize("bezug", ["Wind", "Regen", "Temperatur", "bleibt", "beste_zeit", "schlechteste_zeit"])
def test_pflichtaussage_darf_nicht_fehlen(bezug):
    assert any(f == f"{bezug} fehlt" for f in pruefe(_ohne(bezug), ERGEBNIS))


def test_falsch_angegebener_bezug_hilft_nicht():
    # Der Satz zur schlechtesten Zeit, als Regenverlauf ausgegeben
    assert pruefe(_mit("regenverlauf", "Am ungemütlichsten ist es am Vormittag mit Regen,"), ERGEBNIS)
    assert pruefe(_mit("bleibt", "Der Himmel bleibt grau, und es bleibt trocken."), ERGEBNIS)


@pytest.mark.parametrize("bezug, text", [
    ("Wind", "Heute wird es windiger, gestern waren es nur 20 km/h, heute sind es 60 km/h."),
    ("Wind", "Die Böen nehmen heute deutlich zu, von 20 auf 60 km/h."),
    ("Wind", "Heute wird es deutlich stürmischer als gestern: Die Böen erreichen 60 km/h statt gestern 20 km/h."),
])
def test_andere_richtige_wendungen_gehen_durch(bezug, text):
    assert pruefe(_mit(bezug, text), ERGEBNIS) == []


# Wie GUT, aber in der besten Zeit fallen 0,4 mm; der Regen reicht von 7 bis 16 Uhr.
_FEUCHT = [_stunde(u, regen=3.0 if 17 <= u <= 19 else 0.2 if 10 <= u <= 11 else 0.0, boeen=45.0)
           for u in range(6, 24)]
for _z in _FEUCHT:
    if 10 <= _z["uhr"] <= 12:
        _z["boeen_kmh"] = 28.0
FEUCHT = rechne_probe(_daten(_FEUCHT), "rad")
FEUCHT_GUT = _text(
    ("Wind", "Heute wird es windiger als gestern, die Böen erreichen 45 statt 20 km/h,"),
    ("Regen", "und es ist nass statt trocken."),
    ("bleibt", "Der Himmel bleibt grau, und gefühlt ist es ähnlich kühl."),
    None,
    ("beste_zeit", "Am besten ist es von 10 bis 12 Uhr, dann fällt kaum Regen und der Wind ist schwächer."),
    ("schlechteste_zeit", "Von 17 bis 19 Uhr ist es mit 9 mm Regen und kräftigen Böen am schlechtesten."),
)


def test_regen_in_der_besten_zeit_wird_gesagt_und_widerspricht_sich_nicht():
    assert _zeiten(FEUCHT, "am_besten") == [(10, 12)]
    assert pruefe(FEUCHT_GUT, FEUCHT) == []
    for falsch in ("Am besten ist es von 10 bis 12 Uhr, dann ist der Wind schwächer.",
                   "Am besten ist es von 10 bis 12 Uhr, dann fällt viel Regen und der Wind ist schwächer.",
                   "Am besten ist es von 10 bis 12 Uhr, dann ist es trocken und der Wind schwächer."):
        assert pruefe(_mit("beste_zeit", falsch, FEUCHT_GUT), FEUCHT)
    dazu = copy.deepcopy(FEUCHT_GUT)
    dazu["absatz_2"].insert(0, {"bezug": "regenverlauf", "text": "Von 10 bis 11 Uhr regnet es."})
    assert any("überschneidet" in f for f in pruefe(dazu, FEUCHT))


def test_danach_nur_in_der_richtigen_reihenfolge():
    satz = "Später, von 17 bis 19 Uhr, ist es mit 9 mm Regen am schlechtesten."
    gut = _mit("schlechteste_zeit", satz, FEUCHT_GUT)
    assert pruefe(gut, FEUCHT) == []
    assert pruefe(gut | {"absatz_2": gut["absatz_2"][::-1]}, FEUCHT)
    assert pruefe(_mit("beste_zeit", "Danach ist es von 10 bis 12 Uhr am besten, dann fällt kaum Regen und der Wind ist schwächer.",
                       {**FEUCHT_GUT, "absatz_2": FEUCHT_GUT["absatz_2"][::-1]}), FEUCHT)


def test_mengen_zweier_schlechter_zeiten_duerfen_nicht_vertauscht_werden():
    e = copy.deepcopy(FEUCHT)
    e["am_schlechtesten"]["zeiten"] = [
        {"von_uhr": a, "bis_uhr": b, "hauptgrund": {"grund": "Regen", "wert": mm, "einheit": "mm"},
         "regen": {"wert": mm, "einheit": "mm"}, "boeen": {"wert": 45, "einheit": "km/h"}}
        for a, b, mm in ((6, 8, 7), (17, 19, 9))]
    satz = "Am schlechtesten ist es von 6 bis 8 Uhr mit {} mm Regen und von 17 bis 19 Uhr mit {} mm Regen."
    assert pruefe(_mit("schlechteste_zeit", satz.format(7, 9), FEUCHT_GUT), e) == []
    assert pruefe(_mit("schlechteste_zeit", satz.format(9, 7), FEUCHT_GUT), e)
    assert pruefe(FEUCHT_GUT, e)  # eine der beiden fehlt


@pytest.mark.parametrize("text, gut", [
    ("Heute bleibt es trocken, nachdem es gestern noch nass war.", True),
    ("Heute ist es trocken statt nass.", True),
    ("Heute ist es nass, gestern war es trocken.", False),
    ("Gestern war es noch trocken.", False),
    ("Heute wird es nasser als gestern.", False),
    ("Heute wird es trockener als gestern.", False),  # es fällt gar kein Regen
])
def test_trockener_tag_nach_regen(text, gut):
    d = _daten([_stunde(u) for u in range(6, 24)])
    d["tag"]["gestern"]["regen_mm"] = 12.0
    a = {"absatz_1": [{"bezug": "Regen", "text": text}], "absatz_2": []}
    assert gut == (not [f for f in pruefe(a, rechne_probe(d, "rad")) if f.startswith("Regen")])


@pytest.mark.parametrize("text, gut", [
    ("Es fühlt sich ähnlich kalt an, und der graue Himmel und der Wind bleiben.", True),
    ("Es fühlt sich ähnlich kalt an, und der Himmel bleibt grau und windig.", False),
])
def test_himmel_ist_nicht_windig(text, gut):
    e = copy.deepcopy(ERGEBNIS)
    e["bereiche"] = {**e["bereiche"], **{n: {**e["bereiche"][n], "urteil": "wie gestern"} for n in ("Wind", "Temperatur")}}
    a = {"absatz_1": [{"bezug": "bleibt", "text": text}], "absatz_2": []}
    assert gut == (not [f for f in pruefe(a, e) if f.startswith("bleibt")])


@pytest.mark.parametrize("text, gut", [
    ("Ab 15 Uhr lässt der Wind nach.", True),
    ("Am Nachmittag lässt der Wind nach, mit Böen bis 20 km/h.", True),
    ("Ab 15 Uhr nimmt der Wind zu.", False),
    ("Ab 15 Uhr lässt der Wind nicht nach.", False),
    ("Ab 16 Uhr lässt der Wind nach.", False),
    ("Am Abend lässt der Wind nach.", False),
    ("Ab 15 Uhr lässt der Wind nach, mit Böen bis 50 km/h.", False),
])
def test_windverlauf_im_text(text, gut):
    e = rechne_probe(_daten([_stunde(u, boeen=50.0 if u < 15 else 20.0) for u in range(6, 24)]), "rad")
    a = {"absatz_1": [], "absatz_2": [{"bezug": "wind_laesst_nach", "text": text}]}
    assert gut == (not [f for f in pruefe(a, e) if f.startswith("wind")])


def test_abgelehnter_text_wird_neu_geschrieben_und_nie_ausgegeben(monkeypatch):
    antworten = [_mit("Wind", "Heute wird es ruhiger."), GUT]
    monkeypatch.setattr(probe, "frage_claude", lambda *_: (antworten.pop(0), 0.1))
    r = formuliere(ERGEBNIS)
    assert r["text"] == setze(GUT) and len(r["abgelehnt"]) == 1
    monkeypatch.setattr(probe, "frage_claude", lambda *_: (_ohne("Wind"), 0.1))
    with pytest.raises(Ausfall):
        formuliere(ERGEBNIS)


def test_schema_laesst_nur_gerechnete_bezuege_zu():
    felder = schema(ERGEBNIS)["properties"]
    assert felder["absatz_1"]["items"]["properties"]["bezug"]["enum"] == ["Temperatur", "Regen", "Wind", "bleibt"]


@pytest.mark.parametrize("boeen, erwartet", [
    (lambda u: 50.0, "ähnlich"),
    (lambda u: 50.0 if u < 15 else 20.0, "lässt nach"),
    (lambda u: 20.0 if u < 15 else 50.0, "nimmt zu"),
    (lambda u: 15.0, "schwach"),
])
def test_windverlauf(boeen, erwartet):
    e = rechne_probe(_daten([_stunde(u, boeen=boeen(u)) for u in range(6, 24)]), "rad")
    assert erwartet in json.dumps(e["windverlauf_ab_jetzt"], ensure_ascii=False)


def test_fortbewegung_aus_dem_vergleich_schlaegt_die_vorgabe():
    assert [taetigkeit_von(w) for w in (None, "", "rad", "mtb", "fuss", "ski")] == [
        "rad", "rad", "rad", "rad", "wandern", "allgemein"]


# ---------------------------------------------------------------- Tageslauf
class Welt:
    """Schreibt mit, was nach außen geht."""

    def __init__(self, ordner, ausfall=None):
        self.ordner, self.ausfall, self.gesendet, self.vermerke = ordner, ausfall, [], []

    def text(self, tag):
        if self.ausfall:
            raise self.ausfall
        return {"text": f"Text {tag}"}

    def sende(self, text, nummer):
        self.gesendet.append((nummer, text))
        return 4711

    def lauf(self, tag):
        tageslauf(tag, self.ordner, self.text, self.sende, self.vermerke.append)


def test_endet_nach_sieben_texten_und_meldet_das_einmal(tmp_path):
    w = Welt(tmp_path)
    for i in range(12):
        w.lauf(START + timedelta(days=i))
    assert [n for n, _ in w.gesendet] == [1, 2, 3, 4, 5, 6, 7]
    assert len(w.vermerke) == 1 and "Text 2027-01-06" in w.vermerke[0]


def test_hoechstens_ein_text_je_tag(tmp_path):
    w = Welt(tmp_path)
    w.lauf(START)
    w.lauf(START)
    assert len(w.gesendet) == 1


@pytest.mark.parametrize("tag", [START - timedelta(days=1), ENDE + timedelta(days=1), date(2027, 12, 31)])
def test_ausserhalb_der_probezeit_geschieht_nichts(tmp_path, tag):
    w = Welt(tmp_path)
    w.lauf(tag)
    assert not w.gesendet and not w.vermerke and not list(tmp_path.iterdir())


@pytest.mark.parametrize("ausfall, sichtbar", [
    (Ausfall("Modell nicht erreichbar", "sudo --ort geheimort"), "Modell nicht erreichbar"),
    (KeyError("geheimort"), "KeyError"),
])
def test_ausfall_sendet_nichts_und_vermerkt_ohne_interna(tmp_path, ausfall, sichtbar):
    w = Welt(tmp_path, ausfall)
    w.lauf(START)
    assert not w.gesendet and len(w.vermerke) == 1
    assert sichtbar in w.vermerke[0] and "geheimort" not in w.vermerke[0]


def test_ausgefallener_tag_zaehlt_nicht_als_text(tmp_path):
    Welt(tmp_path, Ausfall("Modell nicht erreichbar")).lauf(START)
    w = Welt(tmp_path)
    w.lauf(START + timedelta(days=1))
    assert w.gesendet[0][0] == 1


def test_uebersprungener_tag_wird_am_naechsten_vermerkt(tmp_path):
    w = Welt(tmp_path)
    w.lauf(START)
    w.lauf(START + timedelta(days=2))
    assert len(w.gesendet) == 2 and len(w.vermerke) == 1 and "2027-01-01" in w.vermerke[0]


# ---------------------------------------------------------------- Abendfassung
def test_abendtext_spricht_von_morgen_und_heute(monkeypatch):
    monkeypatch.setattr(probe, "frage_claude", lambda *_: (GUT, 0.1))
    text = formuliere(ERGEBNIS, abend=True)["text"]
    assert text.startswith("Morgen wird es deutlich windiger als heute, die Böen")
    assert "gestern" not in text.lower()
    assert abendsprache("Heute früh, heute Morgen, anders als gestern.") == "Morgen früh, morgen früh, anders als heute."


@pytest.mark.parametrize("satz", ["Derzeit bleibt der Himmel grau.", "Der Himmel bleibt morgen grau.",
                                  "Morgen bleibt der Himmel grau.", "Der Himmel bleibt jetzt grau."])
def test_abendpruefung_weist_falschen_zeitbezug_ab(satz):
    assert pruefe(GUT, ERGEBNIS, abend=True) == []
    assert pruefe(_mit("bleibt", satz), ERGEBNIS, abend=True)


def test_abend_zaehlt_getrennt_und_beginnt_einen_tag_frueher(tmp_path):
    morgens, abends = Welt(tmp_path), Welt(tmp_path / "abend")
    for i in range(-1, 9):
        morgens.lauf(START + timedelta(days=i))
        tageslauf(START + timedelta(days=i), abends.ordner, abends.text, abends.sende,
                  abends.vermerke.append, abend=True)
    assert [n for n, _ in morgens.gesendet] == [n for n, _ in abends.gesendet] == list(range(1, 8))
    assert abends.gesendet[0][1] == f"Text {START - timedelta(days=1)}"
    assert morgens.gesendet[0][1] == f"Text {START}"
    assert "Abend" in abends.vermerke[0]


@pytest.mark.parametrize("gestern, heute, urteil", [
    (14.6, 6.6, "spürbar trockener"),   # beide „nass“, weniger als die Hälfte
    (17.1, 6.6, "spürbar trockener"),
    (6.6, 14.6, "spürbar nasser"),
    (30.0, 20.0, "spürbar trockener"),  # beide „sehr nass“
    (13.0, 8.0, "wie gestern"),         # genau 5 mm: noch nicht spürbar
])
def test_grosse_regenmenge_zaehlt_auch_innerhalb_einer_stufe(gestern, heute, urteil):
    d = _daten([_stunde(u) for u in range(6, 24)])
    d["tag"]["gestern"]["regen_mm"], d["tag"]["heute"]["regen_mm"] = gestern, heute
    assert rechne_probe(d, "rad")["bereiche"]["Regen"]["urteil"] == urteil
