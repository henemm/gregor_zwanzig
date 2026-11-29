"""#2856: Umgehungen des Breitlauf-Gates (#1477) schliessen.

Der Hook wird wie von der Hook-Schicht aufgerufen (stdin-JSON). Er muss auch ohne
installiertes agent-os-openspec-Plugin laufen (CI, Cloud) -- sonst prueft dort
kein einziger Test das Gate.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
GATE = WURZEL / ".claude" / "hooks" / "broad_test_run_gate.py"
OFFLINE = ("uv run pytest --disable-socket --allow-unix-socket "
           "--allow-hosts=127.0.0.1,::1,localhost --loopback-own-ports --ignore=tests/red/")


def _gate(befehl: str) -> int:
    r = subprocess.run(
        [sys.executable, str(GATE)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": befehl}}),
        capture_output=True, text=True, timeout=30)
    return r.returncode


@pytest.mark.parametrize("befehl", [
    # 1. Werte von Wert-Optionen sind keine benannten Testdateien
    "uv run pytest tests/ --junitxml x.py",
    "uv run pytest --junitxml x.py",
    "uv run pytest --log-file x.py",
    "uv run pytest -W x.py",
    "uv run pytest --cache-dir x.py",
    "uv run pytest --junit-prefix x.py",
    "uv run pytest --debug x.py",
    # 2. Verzeichnis plus Datei: jedes Positionsargument muss Datei/Node-ID sein
    "uv run pytest tests/ a.py",
    "uv run pytest tests/unit a.py::test_x",
    "uv run pytest a.py @argumente.txt",
    # 3. python -mpytest / py.test
    "python -mpytest tests/",
    "uv run python -mpytest",
    "python3 -Impytest tests/",
    "python -m py.test tests/",
    "py.test tests/",
    # ${IFS} und angeklebte Expansion
    "uv run pytest${IFS}tests/",
    "uv run pytest$IFS",
    "uv run pytest$(printf ' tests/')",
    "uv run pytest${X}tests/ a.py",
    # Argumente aus Datei/Umgebung, nicht aus dem Kommandotext erkennbar
    "uv run --env-file e.env pytest tests/a.py",
    "uv run --env-file=e.env pytest tests/a.py",
    "PYTEST_ADDOPTS=tests/ uv run pytest tests/a.py",
    "export PYTEST_ADDOPTS=tests/; uv run pytest tests/a.py",
    # Runner-Flags vor pytest
    # Adversary F001/F002: Flags MIT Wert vor dem Aufruf
    "uv run --with foo --frozen pytest",
    "uv run --python 3.12 --frozen pytest",
    "uv run --extra dev --no-sync pytest tests/",
    "python -X dev -m pytest",
    "uv run python -W error -m pytest tests/",
    "python3 -X importtime -mpytest tests/",
    "foo exec -q pytest tests/",
    # Adversary F003: Shell mit gebuendelten Flags, ssh, su/script -c, watch
    "bash -lc 'uv run pytest'",
    "bash --login -c 'uv run pytest tests/'",
    "zsh -ic 'pytest tests/'",
    "ssh host 'uv run pytest'",
    "su -c 'pytest'",
    "script -q -c 'uv run pytest' /dev/null",
    "watch 'uv run pytest'",
    # Adversary F005: Globs im Pfadteil
    "uv run pytest tests/*.py",
    "uv run pytest tests/tdd/test_*.py",
    "uv run pytest tests/{a,b}.py",
    # Adversary F009-F011: IFS als einziges Trennzeichen, Anker, Kommentar
    "uv${IFS}run${IFS}pytest",
    "uv run pytest a.py.bak",
    "uv run pytest a.py/",
    "uv run pytest #tests/a.py",
    "uv run --frozen pytest tests/",
    "uv run --no-sync pytest",
    "uvx --quiet pytest tests/",
    # Praefix vor der Offline-Form ist keine Offline-Form
    "PYTHONPATH=/x " + OFFLINE,
])
def test_umgehung_wird_blockiert(befehl):
    assert _gate(befehl) == 2, befehl


@pytest.mark.parametrize("befehl", [
    "uv run pytest tests/a.py",
    "uv run pytest tests/a.py tests/b.py::test_x -k 'foo or bar'",
    "uv run pytest -p no:randomly -q tests/a.py",
    "uv run pytest --junitxml=x.xml tests/a.py",
    "uv run pytest --junitxml x.xml tests/a.py",
    "uv run pytest -n 2 --dist loadgroup tests/a.py",
    "uv run pytest -W error::DeprecationWarning tests/a.py",
    "uv run pytest tests/a.py 2>&1 | tail -5",
    "uv run pytest tests/a.py > out.txt 2>&1",
    "uv run pytest tests/a.py &> out.txt",
    "python -m pytest tests/a.py",
    "python3 -mpytest tests/a.py",
    "uv run pytest --co tests/",
    "git commit -mpytest",
    "grep -n pytest datei.txt",
    OFFLINE,
    OFFLINE + " > lauf.log 2>&1",
    # Adversary F006: gebuendelte Kurzflags mit Wert
    "uv run pytest -xk foo tests/a.py",
    "uv run pytest -qk 'a and b' tests/a.py",
    "uv run pytest -vp no:cacheprovider tests/a.py",
    "uv run pytest -xn 2 tests/a.py",
    "uv run pytest -rA tests/a.py",
    "uv run pytest -kfoo tests/a.py",
    # Adversary F007: Paketname
    "uv run --with pytest python x.py",
    # Node-ID mit Klammern ist kein Glob
    "uv run pytest 'tests/a.py::test_x[p-1]'",
    "uv run pytest --help",
])
def test_legitimer_aufruf_bleibt_frei(befehl):
    assert _gate(befehl) == 0, befehl
