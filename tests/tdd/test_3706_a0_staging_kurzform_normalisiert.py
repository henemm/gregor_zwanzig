"""#3706 Scheibe A0: Staging-Werkzeug normalisiert die mehrzeilige Telegram-Kurzform.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md (AC-16)

``staging_kanal_pruefen.py::_pruefe_telegram`` schreibt bei ``stil == "kurzform"``
den Text vor der Uebergabe an den Validator einzeilig (``re.sub(r"\\s*\\n+\\s*", " ", ..)``);
``kanal_validator.py`` und die Hooks bleiben unveraendert. Ersatz-Staging und
Validator-Runner aus #3571/#3573 (echte Klassen, kein Mock()).

RED: das Werkzeug reicht den Mitschrift-Text heute roh (mit Umbruechen) weiter.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.tdd import test_3573_staging_kanal_pruefen as _t3573
from tests.tdd.test_3571_staging_kanal_pruefen import _Runner, _werkzeug

staging = _t3573.staging  # Fixture weiterverwenden

TRIP_MEHRZEILIG = "S3-4 Seg 3-4, Ziel:\nG45->72@Do15 13-18\nR4->12.5@Mi16\n\nRest6@Fr20"


def test_ac16_trip_kurzform_kommt_einzeilig_beim_validator_an(staging):
    staging.telegram_bubbles = [TRIP_MEHRZEILIG]
    runner = _Runner(0)
    assert _t3573._lauf(staging, runner, stil="kurzform") == 0
    assert runner.aufrufe[0]["text"] == (
        "S3-4 Seg 3-4, Ziel: G45->72@Do15 13-18 R4->12.5@Mi16 Rest6@Fr20 [u-kanal-1]"
    ), runner.aufrufe[0]["text"]


def test_ac16_orte_kurzform_kommt_einzeilig_beim_validator_an(tmp_path):
    w = _werkzeug()
    seit = datetime.now(timezone.utc)
    eintraege = [{"zeit": (seit + timedelta(seconds=1)).isoformat(), "kanal": "telegram",
                  "user_id": "u", "text": "O1\nD15\nW-\n\nO2\nD14\nW-"}]
    konfig = tmp_path / "konfig.json"
    konfig.write_text("{}", encoding="utf-8")
    runner = _Runner(0)
    code = w._pruefe_telegram(eintraege, "u", seit, ordner=tmp_path, konfig_pfad=str(konfig),
                              validator_runner=runner, lang="de", stil="kurzform",
                              kind="vergleich")
    assert code == 0
    assert "--kontext" in runner.aufrufe[0]["argv"]
    assert runner.aufrufe[0]["text"] == "O1 D15 W- O2 D14 W-", runner.aufrufe[0]["text"]
