"""#4091 AC-6: Zeilenbildung nach dem Umbau Zeichen fuer Zeichen wie vorher.

SPEC: docs/specs/fast/zeilenbildung-katalog-4091.md, AC-6 (und Belege fuer AC-4/AC-5).

Die Matrix (``tests/tdd/_zeilenbildung_4091_matrix.py``) laeuft ueber den
echten ``TripReportFormatter`` (Trip-Mail HTML + Text, Telegram-Blasen,
Trip-SMS; de und en) und wird gegen den VOR dem Umbau aufgenommenen
Schnappschuss ``tests/fixtures/zeilenbildung_4091_vorher.json`` verglichen.
Kern-Schicht: feste Datenpunkte, gestellte Uhr, kein Netz, kein Mock.
"""
from __future__ import annotations

import json

import pytest

from tests.tdd._zeilenbildung_4091_matrix import FIXTURE, alle, schnappschuss


@pytest.fixture(scope="module")
def ist() -> dict[str, dict[str, str]]:
    return {fall: schnappschuss(aus) for fall, aus in alle().items()}


@pytest.fixture(scope="module")
def vorher() -> dict[str, dict[str, str]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_ac6_jede_ausgabe_zeichengleich_wie_vorher(ist, vorher):
    assert sorted(ist) == sorted(vorher)
    abweichend = [f"{fall}:{kanal}" for fall in vorher for kanal in vorher[fall]
                  if ist[fall][kanal] != vorher[fall][kanal]]
    assert not abweichend, f"Ausgabe weicht vom Vorher-Stand ab: {abweichend}"


def test_ac6_gewitter_kuerzel_genau_einmal_in_der_sms(ist):
    """AC-6: mit Gewitter steht ``TH:`` genau einmal in der Trip-SMS, ohne gar nicht."""
    for fall, aus in ist.items():
        erwartet = 1 if fall.split(".")[0] in ("gewitter_und_art", "nur_gewitter", "alles") else 0
        assert aus["sms"].count("TH:") == erwartet, (fall, aus["sms"])


def test_matrix_durchlaeuft_die_verzweigungen(ist):
    """Nichtstun ist kein Bestehen: Nachtblock da, Windrichtung einmal in der
    Windspalte und einmal als eigene Spalte, Hinweis einmal da und einmal nicht."""
    for fall, aus in ist.items():
        assert ("Nacht am Ziel" in aus["mail_text"]) or ("Night at destination" in aus["mail_text"]), fall
    assert "WDir" not in ist["wind_und_richtung_scale.de"]["mail_text"]
    assert "WDir" in ist["windrichtung_raw.de"]["mail_text"]
    assert "Minimum im 2h-Block" in ist["nur_temperatur.de"]["mail_text"]
    assert "Minimum im 2h-Block" not in ist["nur_gefuehlt.de"]["mail_text"]
