"""Experiment #4192: Die Zahlenprüfung lässt nur belegte Zahlen durch."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from experiment_4192_vortag_llm import pruefe  # noqa: E402

EINGABE = {
    "gestern": {"regenmenge": {"wert": 0.8, "einheit": "mm"},
                "hoechsttemperatur": {"wert": 8, "einheit": "°C"}},
    "heute": {"regenmenge": {"wert": 19, "einheit": "mm"},
              "hoechsttemperatur": {"wert": 10, "einheit": "°C"}},
    "verlauf_heute": {"regenphasen": [{"von_uhr": 9, "bis_uhr": 17}], "staerkster_regen_uhr": 15},
}


def _z(wert, feld, tag="heute"):
    return {"wert": wert, "feld": feld, "tag": tag}


@pytest.mark.parametrize("text, zahlen", [
    ("Es regnet 19 mm statt 0,8 mm.", [_z(19, "regenmenge"), _z(0.8, "regenmenge", "gestern")]),
    ("Regen von 9 bis 17 Uhr.", [_z(9, "von_uhr"), _z(17, "bis_uhr")]),
    ("Keine wesentliche Änderung gegenüber gestern.", []),
])
def test_belegte_zahlen_bestehen(text, zahlen):
    assert pruefe({"text": text, "zahlen": zahlen}, EINGABE) == []


@pytest.mark.parametrize("text, zahlen", [
    ("Es regnet 25 mm.", [_z(25, "regenmenge")]),                      # erfunden
    ("Es regnet 19 mm bei 10 °C.", [_z(19, "regenmenge")]),            # nicht aufgeführt
    ("Gestern fielen 19 mm.", [_z(19, "regenmenge", "gestern")]),      # falscher Tag
    ("Böen bis 19 km/h.", [_z(19, "regenmenge")]),                     # falsche Einheit
    ("Es wird 2 °C milder.", [_z(2, "hoechsttemperatur")]),            # Differenz
    ("Es regnet doppelt so viel.", []),                                # Verhältnis
    ("Ab 14 Uhr regnet es.", [_z(14, "von_uhr")]),                     # erfundene Uhrzeit
])
def test_unbelegte_zahlen_fallen_durch(text, zahlen):
    assert pruefe({"text": text, "zahlen": zahlen}, EINGABE)
