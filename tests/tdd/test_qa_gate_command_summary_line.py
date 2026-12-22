"""qa_gate.test_command muss eine auswertbare pytest-Summenzeile liefern (#3863).

`pyproject.toml` setzt in `addopts` bereits `-q`. Ein zusaetzliches `-q` im
`openspec.yaml`-Befehl senkt die Verbositaet auf -2; pytest unterdrueckt dann die
Summenzeile, und `qa_gate.py --run` urteilt bei gruenem Volllauf AMBIGUOUS.

Der Test fuehrt den konfigurierten Befehl (ohne `nice`/`uv run`, mit
`sys.executable -m pytest`, Projekt-`addopts` aktiv) gegen eine kleine, netzfreie
Testdatei aus und verlangt eine Summenzeile in der Form, die das Gate auswertet.
"""
from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SMALL_TEST_FILE = "tests/test_claude_md_budget.py"

# Gleiche Zeilenform wie qa_gate.py `_find_pytest_summary_line` (Plugin 4.48.50),
# zusaetzlich verlangt: mindestens ein "passed" und ein Laufzeit-Suffix "in X.Ys".
_SUMMARY_LINE_RE = re.compile(
    r"^\s*=*\s*(?:\d+\s+\w+\s*,?\s*)+"
    r"(?:in\s+[\d.]+s\s*(?:\(\d+:\d{2}:\d{2}\)\s*)?"
    r"|\(\d+(?:\.\d+)?(?:ms|s|m|h)\)\s*)?=*\s*$"
)
_PASSED_IN_RE = re.compile(r"^\=*\s*\d+ passed.* in [\d.]+s")
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _configured_flags() -> list[str]:
    """Flags aus openspec.yaml qa_gate.test_command, Praefix bis 'pytest' entfernt."""
    config = yaml.safe_load((REPO_ROOT / "openspec.yaml").read_text(encoding="utf-8"))
    parts = shlex.split(config["qa_gate"]["test_command"])
    assert "pytest" in parts, f"kein pytest im test_command: {parts}"
    return parts[parts.index("pytest") + 1:]


def _run(flags: list[str]) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "-m", "pytest", *flags, SMALL_TEST_FILE]
    return subprocess.run(
        cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=300, check=False
    )


def _summary_line(output: str) -> str | None:
    last = None
    for raw in output.splitlines():
        line = _ANSI_RE.sub("", raw)
        if _SUMMARY_LINE_RE.match(line) and _PASSED_IN_RE.match(line.strip()):
            last = line
    return last


def test_ac1_configured_command_prints_summary_line() -> None:
    """AC-1: konfigurierter Befehl + addopts ⇒ Summenzeile 'N passed … in …s', Exit 0."""
    result = _run(_configured_flags())
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"Exit {result.returncode}:\n{output[-3000:]}"
    assert _summary_line(output) is not None, (
        "Keine auswertbare pytest-Summenzeile (Doppel-'-q'?):\n" + output[-3000:]
    )


def test_ac2_extra_q_suppresses_summary_line() -> None:
    """AC-2 Gegenprobe: zusaetzliches '-q' ⇒ Summenzeile fehlt (Test erkennt Doppel-q)."""
    result = _run([*_configured_flags(), "-q"])
    output = result.stdout + result.stderr
    assert _summary_line(output) is None, (
        "Summenzeile trotz zusaetzlichem '-q' vorhanden:\n" + output[-3000:]
    )
