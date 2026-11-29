"""Briefing-Validator: Soll je Bericht (Morgen/Abend) und Bericht-Flags je Metrik (#3083 H1).

Vorher ungetestet: ``_soll_aus_konfiguration.trip_soll`` filtert die
Grundauswahl je Bericht ueber ``morning_enabled``/``evening_enabled``, und
``briefing_mail_validator._soll_report`` waehlt das Soll nach dem Bericht der
Mail. Mutationen "Flags ignoriert" bzw. "immer Abend" ueberlebten.

Kern-Schicht, ohne Netz: Trip-Mail ueber den echten Versandweg
(``baue_trip_eml``: Loader, ``send_trip_report``, ``build_mime_message``),
Validator als Prozess mit ``--eml --konfig`` aus einer Hook-Kopie.
"""
from __future__ import annotations

import copy
import json

import pytest

from tests.helpers.mail_lang_fixture import validator_lauf
from tests.tdd._einstellung_gleich_mail_trip_fixtures import baue_trip_eml, trip_json

VALIDATOR = "briefing_mail_validator"
FOLGE = ["temperature", "wind", "precipitation"]


def _trip(flags: dict) -> dict:
    """Trip mit Grundauswahl FOLGE; ``flags``: Metrik -> {morning_enabled/evening_enabled}."""
    daten = trip_json(FOLGE)
    for eintrag in daten["display_config"]["metrics"]:
        eintrag.update(flags.get(eintrag["metric_id"], {}))
    return daten


def _lauf(tmp_path, daten: dict, eml: bytes):
    konfig = tmp_path / "trip.json"
    konfig.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    lauf, _ = validator_lauf(tmp_path, VALIDATOR, eml, "--konfig", str(konfig))
    return lauf.returncode, lauf.stdout + lauf.stderr


NUR_MORGENS = {"wind": {"morning_enabled": True, "evening_enabled": False}}
NUR_ABENDS = {"wind": {"morning_enabled": False, "evening_enabled": True}}


@pytest.mark.parametrize("flags, bericht", [
    (NUR_MORGENS, "morning"), (NUR_MORGENS, "evening"),
    (NUR_ABENDS, "morning"), (NUR_ABENDS, "evening"),
])
def test_mail_besteht_gegen_soll_ihres_berichts(monkeypatch, tmp_path, flags, bericht):
    """Morgen- und Abend-Mail mit Bericht-Flag je Metrik bestehen gegen die
    eigene Konfiguration (Soll des Berichts der Mail, Flags beachtet)."""
    daten = _trip(flags)
    eml = baue_trip_eml(copy.deepcopy(daten), report_type=bericht, monkeypatch=monkeypatch)
    code, aus = _lauf(tmp_path, daten, eml)
    assert code == 0, aus


@pytest.mark.parametrize("bericht, andere", [("morning", "evening"), ("evening", "morning")])
def test_mail_gegen_flag_des_anderen_berichts_scheitert_mit_spalte(monkeypatch, tmp_path,
                                                                   bericht, andere):
    """Gegenprobe: dieselbe Mail gegen eine Konfiguration, in der Wind nur im
    ANDEREN Bericht an ist -> der Validator meldet die Wind-Spalte."""
    an_im_bericht = {"wind": {f"{bericht}_enabled": True, f"{andere}_enabled": False}}
    an_im_anderen = {"wind": {f"{bericht}_enabled": False, f"{andere}_enabled": True}}
    eml = baue_trip_eml(_trip(an_im_bericht), report_type=bericht, monkeypatch=monkeypatch)
    code, aus = _lauf(tmp_path, _trip(an_im_anderen), eml)
    assert code == 1, aus
    assert "SOLL:" in aus and "Wind" in aus, aus
