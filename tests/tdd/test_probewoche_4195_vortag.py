"""Probewoche #4195: gefühlte Temperaturen, beide fast gleich guten Zeiten, kurze Sätze,
höchstens ein Text je Tag und Ende nach sieben Texten.

Erfundene Wetterdaten."""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from probewoche_4195_vortag import (  # noqa: E402
    ENDE,
    START,
    Ausfall,
    pruefe_probe,
    rechne_probe,
    setze_probe,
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
GUT = {
    "bereiche": [{"name": "Wind", "text": "Deutlich ruppiger, Böen bis 60 km/h statt 20 km/h."},
                 {"name": "Temperatur", "text": "Gefühlt kälter, höchstens 3 °C statt 8 °C."},
                 {"name": "Regen", "text": "Nass statt trocken."}],
    "heute": "Der Tag ist nass und böig.",
    "schlechteste_zeit": "von 16 bis 18 Uhr mit Böen bis 60 km/h.",
    "beste_zeit": "von 11 bis 13 Uhr und von 20 bis 22 Uhr, dann ist es ruhiger.",
}


def _zeiten(e, name):
    return [(z["von_uhr"], z["bis_uhr"]) for z in e[name]["zeiten"]]


def test_fast_gleich_gute_zeiten_werden_beide_genannt():
    assert _zeiten(ERGEBNIS, "am_besten") == [(11, 13), (20, 22)]
    assert _zeiten(ERGEBNIS, "am_schlechtesten") == [(16, 18)]
    assert pruefe_probe(GUT, ERGEBNIS) == []


def test_text_mit_nur_einer_der_beiden_zeiten_faellt_durch():
    assert pruefe_probe(GUT | {"beste_zeit": "von 11 bis 13 Uhr, dann ist es ruhiger."}, ERGEBNIS)


def test_angrenzende_fast_gleiche_zeiten_werden_eine():
    heute = [_stunde(u, regen=2.0, boeen=20.0 if 10 <= u <= 15 else 60.0) for u in range(6, 24)]
    assert _zeiten(rechne_probe(_daten(heute), "rad"), "am_besten") == [(10, 15)]


def test_gleichmaessiger_tag_nennt_keine_zeiten():
    e = rechne_probe(_daten([_stunde(u) for u in range(6, 24)]), "rad")
    text = setze_probe({"bereiche": [], "heute": "Ruhig."}, e)
    assert e["am_besten"] is e["am_schlechtesten"] is None
    assert "Am besten" not in text and "keine Zeit ist deutlich besser" in text
    assert "Keine spürbare Änderung" in text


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


@pytest.mark.parametrize("name, text", [
    ("Temperatur", "Gefühlt kälter, höchstens 14 °C."),              # gemessener Wert
    ("Temperatur", "Kälter, höchstens 3 °C statt 8 °C."),            # nicht als gefühlt benannt
    ("Temperatur", "Gefühlt milder, höchstens 3 °C."),               # Richtung falsch
    ("Wind", "Böen bis 60 km/h, 40 km/h mehr als die 20 km/h."),     # drei Zahlen
    ("Wind", "Es wird ruppiger. Böen bis 60 km/h."),                 # zwei Sätze
])
def test_bereich_faellt_durch(name, text):
    antwort = copy.deepcopy(GUT)
    next(b for b in antwort["bereiche"] if b["name"] == name)["text"] = text
    assert pruefe_probe(antwort, ERGEBNIS)


@pytest.mark.parametrize("feld, text", [
    ("schlechteste_zeit", "von 16 bis 18 Uhr mit Böen bis 61 km/h."),         # erfunden
    ("schlechteste_zeit", "von 16 bis 18 Uhr mit Böen bis 20 km/h."),         # Wert von gestern
    ("schlechteste_zeit", "von 16 bis 18 Uhr. Dann stürmt es."),              # zwei Sätze
    ("schlechteste_zeit", "von 16 bis 18 Uhr, " + "sehr " * 25 + "windig."),  # zu lang
    ("heute", "Es sind 3 °C."),                                               # nicht als gefühlt benannt
    ("heute", "Es regnet doppelt so viel."),
])
def test_unbelegtes_oder_langes_faellt_durch(feld, text):
    assert pruefe_probe(copy.deepcopy(GUT) | {feld: text}, ERGEBNIS)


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
def test_abendtext_spricht_von_morgen_und_heute():
    text = setze_probe(GUT | {"heute": "Heute ist es nass, anders als gestern."}, ERGEBNIS, abend=True)
    assert "\nMorgen: Morgen ist es nass, anders als heute." in text
    assert "gestern" not in text.lower() and "Heute:" not in text
    ruhig = rechne_probe(_daten([_stunde(u) for u in range(6, 24)]), "rad")
    leer = setze_probe({"bereiche": [], "heute": "Ruhig."}, ruhig, abend=True)
    assert "Keine spürbare Änderung zu heute." in leer and "gestern" not in leer
    assert "Wie heute:" in setze_probe(GUT | {"bereiche": GUT["bereiche"][:1]}, ruhig | {
        "bereiche": ruhig["bereiche"] | {"Wind": ERGEBNIS["bereiche"]["Wind"]}}, abend=True)


@pytest.mark.parametrize("wort", ["ab jetzt", "morgen", "derzeit"])
def test_abendpruefung_weist_falschen_zeitbezug_ab(wort):
    antwort = GUT | {"heute": f"Es ist {wort} nass und böig."}
    assert pruefe_probe(antwort, ERGEBNIS, abend=True)
    assert pruefe_probe(GUT, ERGEBNIS, abend=True) == []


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
