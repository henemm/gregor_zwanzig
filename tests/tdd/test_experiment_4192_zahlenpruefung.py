"""Experiment #4192: Der Code rechnet die Urteile, die Prüfung lässt nur Belegtes durch.

Erfundene Wetterdaten."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from experiment_4192_vortag_llm import pruefe_c, rechne  # noqa: E402


def _stunde(uhr, regen, boeen, gefuehlt=5.0):
    return {"uhr": uhr, "temp_c": 9.0, "gefuehlt_c": gefuehlt, "regen_mm": regen, "regenrisiko_pct": 50,
            "wind_kmh": 20.0, "boeen_kmh": boeen, "wolken_pct": 90, "tageslicht": 1}


def _tag(regen, boeen, temp=9.0, gefuehlt=5.0):
    return {"temp_min": 5.0, "temp_max": temp, "gefuehlt_min": 1.0, "gefuehlt_max": gefuehlt,
            "regen_mm": regen, "wind_max": 25.0, "boeen_max": boeen, "sonne_h": 1.0,
            "wolken_pct": 90, "gewitter": "NONE"}


# Heute: trocken bis 13 Uhr, 14 bis 16 Uhr kräftiger Regen, ab 18 Uhr wenig Wind.
_HEUTE = [_stunde(u, 2.0 if 14 <= u <= 16 else 0.0, 20.0 if u >= 18 else 45.0) for u in range(6, 24)]
DATEN = {
    "jetzt": "08:10", "unternehmungsart": "allgemein",
    "tag": {"gestern": _tag(0.0, 41.0), "heute": _tag(6.0, 45.0)},
    "stunden": {"gestern": [_stunde(u, 0.0, 41.0) for u in range(6, 24)], "heute": _HEUTE},
}
ERGEBNIS = rechne(DATEN)
GUT = {
    "bereiche": [{"name": "Regen", "text": "Nass mit 6 mm statt trocken wie gestern."}],
    "wie_gestern": ["Wind"], "heute": "Nachmittags regnet es, ab 18 Uhr lässt der Wind nach.",
    "schlechteste_zeit": "von 14 bis 16 Uhr mit 6 mm Regen.",
    "beste_zeit": "von 18 bis 20 Uhr, trocken und mit Böen nur bis 20 km/h.",
}


def test_code_urteilt_je_bereich_und_findet_die_fenster():
    urteile = {n: b["urteil"] for n, b in ERGEBNIS["bereiche"].items()}
    assert urteile == {"Temperatur": "wie gestern", "Regen": "spürbar nasser", "Wind": "wie gestern",
                       "Sonne/Wolken": "wie gestern", "Gewitter/Glätte": "wie gestern"}
    assert (ERGEBNIS["am_schlechtesten"]["von_uhr"], ERGEBNIS["am_schlechtesten"]["bis_uhr"]) == (14, 16)
    assert (ERGEBNIS["am_besten"]["von_uhr"], ERGEBNIS["am_besten"]["bis_uhr"]) == (18, 20)
    assert ERGEBNIS["windverlauf_ab_jetzt"]["ab_uhr"] == 18


def test_belegter_text_besteht():
    assert pruefe_c(GUT, ERGEBNIS) == []


@pytest.mark.parametrize("feld, text", [
    ("heute", "Es fallen 9 mm."),                                  # erfundene Zahl
    ("heute", "Böen bis 6 km/h."),                                 # richtige Zahl, falsche Einheit
    ("heute", "Es regnet doppelt so viel."),                       # selbst gerechnetes Verhältnis
    ("schlechteste_zeit", "von 18 bis 20 Uhr mit Regen."),         # Fenster vertauscht
    ("beste_zeit", "am Abend."),                                   # Uhrzeit fehlt
])
def test_unbelegter_text_faellt_durch(feld, text):
    antwort = copy.deepcopy(GUT) | {feld: text}
    assert pruefe_c(antwort, ERGEBNIS)


def test_gegen_die_daten_gerichtetes_urteil_faellt_durch():
    antwort = copy.deepcopy(GUT)
    antwort["bereiche"][0]["text"] = "Heute deutlich trockener."
    assert pruefe_c(antwort, ERGEBNIS)
    antwort = copy.deepcopy(GUT)
    antwort["bereiche"].append({"name": "Wind", "text": "Es wird windiger."})
    assert pruefe_c(antwort, ERGEBNIS)


def test_stunden_mit_regen_sind_belegt():
    antwort = copy.deepcopy(GUT) | {"heute": "Regen fällt um 14, 15 und 16 Uhr."}
    assert pruefe_c(antwort, ERGEBNIS) == []


def test_taetigkeit_aendert_das_fenster_nur_wenn_sie_mitrechnet():
    # Morgens nass und ruhig, nachmittags trocken und stürmisch, dazwischen nur nass.
    stunden = ([_stunde(u, 1.5, 25.0) for u in range(9, 12)] + [_stunde(u, 0.5, 40.0) for u in range(12, 15)]
               + [_stunde(u, 0.0, 65.0) for u in range(15, 18)])
    d = DATEN | {"stunden": {"gestern": DATEN["stunden"]["gestern"], "heute": stunden}}

    def schlechteste(*a):
        return rechne(d, *a)["am_schlechtesten"]["von_uhr"]
    assert schlechteste("allgemein") == schlechteste("rad", False) == 9
    assert schlechteste("rad") == 15
