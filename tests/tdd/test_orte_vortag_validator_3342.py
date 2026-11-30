"""Issue #3342, AC-18: Orte-Validator ``email_spec_validator.py`` prueft den Block
"Vergleich zum Vortag" gegen das Soll ``display_config.show_yesterday_comparison``.

Die ausfuehrliche Mail kommt aus der echten Kette (``_orte_eml``); fuer die
Gegenprobe "Block vorhanden" wird der Block in beide Teile derselben Mail
eingefuegt. Validator laeuft als echter Prozess mit ``--eml``/``--konfig``.

    uv run pytest tests/tdd/test_orte_vortag_validator_3342.py -v
"""
from __future__ import annotations

import copy
import email
import json
from email import policy
from pathlib import Path

from tests.helpers.mail_lang_fixture import validator_lauf
from tests.tdd.test_einstellung_gleich_mail_validatoren import _ORTSNAMEN, _orte_eml, _orte_preset

ORTE = "email_spec_validator"


def _preset(schalter) -> dict:
    p = copy.deepcopy(_orte_preset())
    if schalter is not None:
        p["display_config"]["show_yesterday_comparison"] = schalter
    return p


def _konfig(tmp_path: Path, schalter) -> str:
    pfad = tmp_path / "orte_3342.json"
    pfad.write_text(json.dumps({"preset": _preset(schalter), "orte": _ORTSNAMEN}, ensure_ascii=False),
                    encoding="utf-8")
    return str(pfad)


def _lauf(tmp_path, eml: bytes, schalter):
    lauf, _ = validator_lauf(tmp_path, ORTE, eml, "--konfig", _konfig(tmp_path, schalter))
    return lauf.returncode, lauf.stdout + lauf.stderr


def _mit_block(eml: bytes, titel: str) -> bytes:
    msg = email.message_from_bytes(eml, policy=policy.default)
    text = msg.get_body(("plain",))
    html = msg.get_body(("html",))
    text.set_content(text.get_content().replace("\n", f"\n{titel}\nKufstein: wärmer\n\n", 1))
    html.set_content(html.get_content().replace("</table>", f"</table><div>{titel}</div>", 1), subtype="html")
    return msg.as_bytes()


def test_soll_aus_ohne_block_besteht(monkeypatch, tmp_path):
    eml = _orte_eml(monkeypatch, _preset(None))
    code, aus = _lauf(tmp_path, eml, None)
    assert code == 0, aus


def test_soll_an_ohne_block_scheitert(monkeypatch, tmp_path):
    eml = _orte_eml(monkeypatch, _preset(None))
    code, aus = _lauf(tmp_path, eml, True)
    assert code == 1 and "VORTAG: Block" in aus and "fehlt" in aus, aus


def test_soll_aus_mit_block_scheitert(monkeypatch, tmp_path):
    eml = _mit_block(_orte_eml(monkeypatch, _preset(None)), "VERGLEICH ZUM VORTAG")
    code, aus = _lauf(tmp_path, eml, False)
    assert code == 1 and "VORTAG: Block" in aus and "obwohl der Schalter aus ist" in aus, aus


def test_soll_an_mit_block_besteht(monkeypatch, tmp_path):
    """Titel enthaelt "Vergleich" -- darf nicht als alter Bereichsname gelten."""
    eml = _mit_block(_orte_eml(monkeypatch, _preset(True)), "VERGLEICH ZUM VORTAG")
    code, aus = _lauf(tmp_path, eml, True)
    assert code == 0, aus
