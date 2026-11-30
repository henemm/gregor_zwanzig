"""#3588 (S6b, Epic #2791, ADR-0107 Nr. 5): Der Orte-Mail-Validator hat keine
feste Untergrenze 3 mehr. Ohne ``--konfig`` und ohne ``--min-locations`` genuegt
ein Ort; ein gesetzter Wert und die Ortszahl aus ``--konfig`` gelten weiter.

Pruefling ist eine echt gerenderte Orte-Mail aus dem Versandweg
(``send_one_compare_preset``), ohne Netz, ohne Mock der geprueften Logik.
"""
from __future__ import annotations

import email
import importlib.util
from email import policy
from pathlib import Path

from tests.tdd.test_einstellung_gleich_mail_validatoren import (
    ORTE,
    _lauf,
    _orte_eml,
    _orte_konfig,
    _orte_preset,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = REPO_ROOT / ".claude" / "hooks" / "email_spec_validator.py"


def _validator():
    spec = importlib.util.spec_from_file_location("esv3588", str(VALIDATOR_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ein_ort_eml(monkeypatch) -> bytes:
    return _orte_eml(monkeypatch, _orte_preset(orte=("golden-0",)))


def test_ac1_ein_ort_ohne_konfig_besteht_cli(monkeypatch, tmp_path):
    """AC-1: echte Ein-Ort-Mail, Validator ohne --konfig/--min-locations -> Exit 0."""
    code, aus = _lauf(tmp_path, ORTE, _ein_ort_eml(monkeypatch))
    assert code == 0, aus
    assert "LOCATIONS:" not in aus, aus


def test_ac1_ein_ort_ohne_konfig_besteht_api(monkeypatch):
    """AC-1 (Python-Aufruf): ``validate_message`` ohne ``min_locations`` meldet
    bei einer Ein-Ort-Mail keinen LOCATIONS-Fehler."""
    esv = _validator()
    msg = email.message_from_bytes(_ein_ort_eml(monkeypatch), policy=policy.compat32)
    _ok, fehler = esv.validate_message(msg)
    assert not [f for f in fehler if f.startswith("LOCATIONS:")], fehler


def test_ac2_min_locations_gesetzt_hat_vorrang(monkeypatch, tmp_path):
    """AC-2: ein ausdruecklich gesetztes --min-locations 2 laesst die Ein-Ort-Mail scheitern."""
    code, aus = _lauf(tmp_path, ORTE, _ein_ort_eml(monkeypatch), "--min-locations", "2")
    assert code == 1, aus
    assert "LOCATIONS: 1 Locations gefunden, erwartet: mindestens 2" in aus, aus


def test_ac3_mindestzahl_ohne_konfig_ist_eins_mit_konfig_ortszahl(monkeypatch, tmp_path):
    """AC-3: ohne Konfiguration Soll 1; eine Orte-Konfiguration mit drei
    Orten verlangt drei (eine Zwei-Orte-Mail scheitert dagegen)."""
    esv = _validator()
    assert esv._min_orte(None, None) == 1
    assert esv._min_orte(None, {"irgendwas": 1}) == 1  # Konfiguration ohne Orte-Kontext
    eml = _orte_eml(monkeypatch, _orte_preset(orte=("golden-2", "golden-0")))
    code, aus = _lauf(tmp_path, ORTE, eml, "--konfig", _orte_konfig(tmp_path, _orte_preset(), "ac3"))
    assert code == 1 and "erwartet: mindestens 3" in aus, aus


def test_ac4_mail_ohne_ort_scheitert():
    """AC-4: Untergrenze 1 wirkt -- ohne jede Ortsspalte bleibt ein LOCATIONS-Fehler,
    auch mit dem Standardwert."""
    esv = _validator()
    fehler = esv.validate_location_count("")
    assert fehler and fehler[0].startswith("LOCATIONS: 0 Locations gefunden"), fehler
    assert "mindestens 1" in fehler[0], fehler
