"""``--eml`` beachtet ``--subject-contains`` in allen vier Mail-Validatoren (#2816).

Vorher pruefte der ``--eml``-Zweig nur ``--lang``/``--to-contains``; ein fremdes
Betreff-Fragment (Lauf-Token eines anderen Laufs) meldete still OK. Jetzt
gilt der Betreff-Filter zentral in ``_e2e_paths.eml_auswahl_fehler``.

Kern-Schicht: echte Fixture-Mails aus ``tests/fixtures/mail`` (Renderer-Pfad),
Validatoren als Prozess (``--eml``) aus einer Hook-Kopie.
"""
from __future__ import annotations

import pytest

from tests.helpers.mail_lang_fixture import lade, validator_lauf

FAELLE = {
    "official_alert_mail_validator": "official_alert_de.eml",
    "radar_alert_mail_validator": "radar_alert_de.eml",
    "email_spec_validator": "compare_de.eml",
    "briefing_mail_validator": "briefing_compact_de.eml",
}


@pytest.mark.parametrize("validator", list(FAELLE))
def test_passendes_fragment_besteht(tmp_path, validator):
    lauf, _ = validator_lauf(tmp_path, validator, lade(FAELLE[validator]),
                             "--subject-contains", "Golden")
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr


@pytest.mark.parametrize("validator", list(FAELLE))
def test_fremdes_fragment_faellt(tmp_path, validator):
    lauf, _ = validator_lauf(tmp_path, validator, lade(FAELLE[validator]),
                             "--subject-contains", "fremdtoken42")
    ausgabe = lauf.stdout + lauf.stderr
    assert lauf.returncode != 0, ausgabe
    assert "fremdtoken42" in ausgabe and "Betreff" in ausgabe, ausgabe


@pytest.mark.parametrize("validator", list(FAELLE))
@pytest.mark.parametrize("leer", ["", "   "])
def test_leeres_fragment_mit_eml_ist_technischer_fehler(tmp_path, validator, leer):
    lauf, _ = validator_lauf(tmp_path, validator, lade(FAELLE[validator]),
                             "--subject-contains", leer)
    ausgabe = lauf.stdout + lauf.stderr
    assert lauf.returncode == 2, ausgabe
    assert "leer" in ausgabe.lower(), ausgabe
