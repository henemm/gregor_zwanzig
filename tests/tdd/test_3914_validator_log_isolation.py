"""Issue #3914: Testlaeufe schreiben keine Validator-Nachweise ins geteilte ``_log``.

SPEC: docs/specs/fast/validator-log-isolation-3914.md (AC-1, AC-2)

Die echten Validatoren aus ``.claude/hooks/`` (keine Kopien) schreiben ihr
Protokoll. Die Session-Fixture in ``tests/conftest.py`` setzt
``GZ_WORKFLOW_LOG_DIR`` auf einen Wegwerf-Ordner; dort muss die Datei liegen,
und der Dateibestand des geteilten ``.claude/workflows/_log`` (das
``renderer_mail_gate`` liest) bleibt unveraendert. Kein Mock: echte Dateien.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_HOOKS = _REPO_ROOT / ".claude" / "hooks"
_WORKFLOW = "test-3914-isolation"

# (Datei, Log-Glob, Aufruf der Schreibfunktion)
_VALIDATOREN = [
    ("briefing_mail_validator", "*_briefing_validation.yaml",
     lambda m: m._write_validation_log(success=True, errors=[])),
    ("email_spec_validator", "*_email_validation.yaml",
     lambda m: m._write_validation_log(success=True, errors=[], min_locations=3)),
    ("radar_alert_mail_validator", "*_radar_alert_validation.yaml",
     lambda m: m._write_validation_log(success=True, errors=[])),
    ("official_alert_mail_validator", "*_official_alert_validation.yaml",
     lambda m: m._write_validation_log(success=True, errors=[])),
    ("deviation_alert_mail_validator", "*_deviation_alert_validation.yaml",
     lambda m: m._write_validation_log(success=True, errors=[])),
    ("kanal_validator", "*_kanal_validation.yaml",
     lambda m: m.schreibe_log(None, code=0, kanal="sms", fehler=[], lang="de", text="t")),
]


def _lade(name: str):
    if str(_HOOKS) not in sys.path:
        sys.path.insert(0, str(_HOOKS))
    spec = importlib.util.spec_from_file_location(f"gz3914_{name}", str(_HOOKS / f"{name}.py"))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _geteiltes_log() -> Path:
    """Der Betriebs-Ablageort: ``_log`` im geteilten Hauptrepo (git-common-dir)."""
    if str(_HOOKS) not in sys.path:
        sys.path.insert(0, str(_HOOKS))
    import _e2e_paths

    shared = _e2e_paths.shared_repo_dir(cwd=_HOOKS)
    assert shared is not None, "Testvoraussetzung: Worktree liegt in einem Git-Repo"
    return shared / ".claude" / "workflows" / "_log"


def _bestand(ordner: Path) -> set[str]:
    return {p.name for p in ordner.iterdir()} if ordner.is_dir() else set()


@pytest.mark.parametrize("name,muster,schreibe", _VALIDATOREN, ids=[v[0] for v in _VALIDATOREN])
def test_ac1_testlauf_schreibt_nicht_ins_geteilte_log(monkeypatch, name, muster, schreibe):
    """AC-1: Given ein Testlauf (Umleitung aus tests/conftest.py) / When der
    Validator sein Protokoll schreibt / Then liegt die Datei im temporaeren
    Verzeichnis und das geteilte Protokoll-Verzeichnis ist unveraendert."""
    umleitung = os.environ.get("GZ_WORKFLOW_LOG_DIR")
    assert umleitung, "tests/conftest.py muss GZ_WORKFLOW_LOG_DIR fuer den Testlauf setzen"
    ziel = Path(umleitung)
    geteilt = _geteiltes_log()
    assert ziel.resolve() != geteilt.resolve()

    # Eigene Workflow-ID: selbst ein Leck zaehlte nie als Nachweis des aktiven Workflows.
    monkeypatch.setenv("OPENSPEC_ACTIVE_WORKFLOW", _WORKFLOW)
    mod = _lade(name)
    vorher_geteilt = _bestand(geteilt)
    vorher_ziel = set(ziel.glob(muster))

    schreibe(mod)

    neu = set(ziel.glob(muster)) - vorher_ziel
    assert neu, f"{name}: kein neues Protokoll im temporaeren Ordner {ziel}"
    assert all(_WORKFLOW in p.name for p in neu), neu
    assert _bestand(geteilt) == vorher_geteilt, (
        f"{name}: geteiltes _log veraendert: {_bestand(geteilt) - vorher_geteilt}"
    )


def test_ac2_ohne_variable_gilt_der_geteilte_ablageort(monkeypatch):
    """AC-2: Given GZ_WORKFLOW_LOG_DIR ist nicht gesetzt (Betrieb) / When der
    Ablageort bestimmt wird / Then ist es unveraendert das geteilte ``_log``."""
    kanal = _lade("kanal_validator")
    monkeypatch.delenv("GZ_WORKFLOW_LOG_DIR", raising=False)
    assert kanal._standard_log_dir().resolve() == _geteiltes_log().resolve()

    monkeypatch.setenv("GZ_WORKFLOW_LOG_DIR", "   ")
    assert kanal._standard_log_dir().resolve() == _geteiltes_log().resolve(), (
        "eine leere Variable darf nicht umleiten"
    )
