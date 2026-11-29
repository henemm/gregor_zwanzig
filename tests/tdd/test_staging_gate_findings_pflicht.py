"""staging_gate --write-verdict: ohne lesbare Findings-Datei kein Nachweis (#2773).

Vorher schrieb ``--findings-json <pfad>`` bei FEHLENDER Datei still einen
VERIFIED-Nachweis mit leerer Findings-Liste (Exit 0). Ein leerer Nachweis ist
kein Beleg: fehlende Datei => Exit != 0, kein Artefakt. Ohne ``--findings-json``
gilt dasselbe, mit klarer Meldung statt eines JSON-Lesefehlers auf /dev/null.

Mock-frei: Modul echt geladen, ``write_verdict``/``main`` direkt; nur die
unbeteiligten Telegram-/Browser-Gates ueber ihre Seams auf No-Op (Muster
test_staging_gate_verdict_merge.py).
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".claude" / "hooks"

if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))
_spec = importlib.util.spec_from_file_location("staging_gate_findings_pflicht",
                                               str(HOOKS_DIR / "staging_gate.py"))
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


@pytest.fixture(autouse=True)
def _unbeteiligte_gates(monkeypatch):
    monkeypatch.setattr(mod, "_telegram_live_gate", lambda: 0)
    monkeypatch.setattr(mod, "_frontend_browser_gate", lambda scope, checked=None: 0)


def _call(findings_path, e2e_path: Path) -> int:
    return mod.write_verdict("VERIFIED: alle ACs gruen", findings_path, e2e_path=e2e_path,
                             scope_override="backend", langs=["de", "en"])


def test_fehlende_findings_datei_schreibt_keinen_nachweis(tmp_path, capsys):
    out = tmp_path / "e2e" / "out.json"
    rc = _call(tmp_path / "gibt_es_nicht.json", out)
    assert rc != 0
    assert not out.exists(), "ohne Findings-Datei darf kein Nachweis entstehen"
    assert "gibt_es_nicht.json" in capsys.readouterr().err


def test_ohne_findings_json_kein_nachweis_mit_klarer_meldung(tmp_path, monkeypatch, capsys):
    out = tmp_path / "e2e" / "out.json"
    monkeypatch.setattr(sys, "argv", ["staging_gate", "--write-verdict", "VERIFIED: ok",
                                      "--langs", "de,en", "--scope", "backend",
                                      "--e2e-path", str(out)])
    assert mod.main() != 0
    assert not out.exists()
    fehler = capsys.readouterr().err
    assert "--findings-json" in fehler and "Expecting value" not in fehler, fehler


def test_vorhandene_findings_datei_schreibt_nachweis(tmp_path):
    """Gegenprobe: mit vorhandener Datei entsteht der Nachweis samt Findings."""
    findings = tmp_path / "findings.json"
    findings.write_text(json.dumps([{"ac": "AC-1", "status": "PASS", "url": "/",
                                     "evidence": "gemessen"}]))
    out = tmp_path / "e2e" / "out.json"
    assert _call(findings, out) == 0
    daten = json.loads(out.read_text())
    assert [f["ac"] for f in daten["findings"]] == ["AC-1"]
