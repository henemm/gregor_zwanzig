"""Issue #3354: --format compact beim Orts-Vergleich der Staging-Mailpruefung.

Spec: docs/specs/modules/feat_3354_compact_orte_mailpruefung.md (AC-1 bis AC-4)
Ersatz-Staging und Validator-Mails wie in den bestehenden Tests (kein Mock).
"""
from __future__ import annotations

import json

import pytest

from tests.helpers.mail_lang_fixture import validator_lauf
from tests.tdd.test_einstellung_gleich_mail_validatoren import _ORTSNAMEN
from tests.tdd.test_orte_kompakt_validator_3059 import _kompakt_eml, _orte_eml, _preset
from tests.tdd.test_staging_mail_pruefweg import _Runner, _Staging, _ZustandRunner, _posts, _werkzeug


@pytest.fixture
def staging():
    s = _Staging()
    yield s
    s.schliessen()


def test_ac1_preset_traegt_format_nur_bei_compact(staging):
    w = _werkzeug()
    assert w.fuehre_lauf(["compare"], api=staging.api(w), validator_runner=_Runner(), tag="c1-aaaa",
                         email_format="compact") == 0
    assert w.fuehre_lauf(["compare"], api=staging.api(w), validator_runner=_Runner(), tag="c1-bbbb") == 0
    compact, full = _posts(staging, "/api/compare/presets")
    assert compact["display_config"]["email_format"] == "compact"
    assert "display_config" not in full


def test_ac2_compact_ruft_validator_mit_konfig_und_orte(staging):
    w = _werkzeug()
    r = _ZustandRunner()
    assert w.fuehre_lauf(["compare"], api=staging.api(w), validator_runner=r, tag="c2-aaaa",
                         email_format="compact") == 0
    (argv,) = r.aufrufe
    assert "--konfig" in argv and "--orte" in argv
    assert r.konfig[0]["display_config"]["email_format"] == "compact"


@pytest.mark.parametrize("pfad,format_", [("compare", "full"), ("trip", "compact")])
def test_ac4_sonst_ohne_konfig(staging, pfad, format_):
    w = _werkzeug()
    r = _ZustandRunner()
    assert w.fuehre_lauf([pfad], api=staging.api(w), validator_runner=r, tag="c4-aaaa",
                         email_format=format_) == 0
    assert "--konfig" not in r.aufrufe[0]


class _EchterValidatorRunner:
    """Reicht das Format-Soll des Werkzeugs (--konfig) an den echten Validator mit fester Mail (--eml).

    Ortsnamen und Ortsfolge stammen aus der Fixture-Mail; das Format-Soll aus der vom Werkzeug
    erzeugten Konfiguration."""

    def __init__(self, ordner, eml: bytes):
        ordner.mkdir()
        self.ordner, self.eml, self.aus = ordner, eml, ""

    def __call__(self, argv):
        konfig = json.loads(open(argv[argv.index("--konfig") + 1], encoding="utf-8").read())
        fix = _preset(konfig["display_config"].get("email_format"))
        huelle = self.ordner / "huelle.json"
        huelle.write_text(json.dumps({"preset": fix, "orte": _ORTSNAMEN}), encoding="utf-8")
        lauf, _ = validator_lauf(self.ordner, "email_spec_validator", self.eml, "--konfig", str(huelle))
        self.aus = lauf.stdout + lauf.stderr
        return lauf.returncode


def test_ac3_gegenprobe_ausfuehrliche_mail_rot_kompakte_gruen(staging, monkeypatch, tmp_path):
    w = _werkzeug()
    voll = _EchterValidatorRunner(tmp_path / "voll", _orte_eml(monkeypatch, _preset(None)))
    code = w.fuehre_lauf(["compare"], api=staging.api(w), validator_runner=voll, tag="c3-aaaa",
                         email_format="compact")
    assert code == 1 and "SOLL: Format 'full' statt 'compact'" in voll.aus, voll.aus

    kompakt = _EchterValidatorRunner(tmp_path / "kompakt", _kompakt_eml())
    assert w.fuehre_lauf(["compare"], api=staging.api(w), validator_runner=kompakt, tag="c3-bbbb",
                         email_format="compact") == 0, kompakt.aus
