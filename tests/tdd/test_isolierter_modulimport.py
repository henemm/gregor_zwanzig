"""Module laden auch als erster Import in einem frischen Prozess (#3658).

Zirkel trip_command_processor <-> output.renderers: Jeder Test startet einen
frischen Interpreter (keine vorgeladenen Module), damit die Lade-Reihenfolge
des Gesamtlaufs den Zirkel nicht verdeckt.
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"


def _frischer_import(code: str) -> subprocess.CompletedProcess:
    prolog = (
        f"import sys; sys.path.insert(0, {str(SRC)!r}); "
        f"sys.path.insert(1, {str(REPO)!r})\n"
    )
    return subprocess.run(
        [sys.executable, "-c", prolog + code],
        cwd=str(REPO), capture_output=True, text=True, timeout=120,
    )


def test_ac1_trip_command_processor_laedt_als_erstes():
    r = _frischer_import(
        "import services.trip_command_processor as m\n"
        "assert callable(m.command_rows), 'command_rows fehlt'\n"
    )
    assert r.returncode == 0, f"Import scheiterte:\n{r.stderr}"


def test_ac2_command_block_laedt_als_erstes():
    r = _frischer_import("import output.renderers.email.command_block\n")
    assert r.returncode == 0, f"Import scheiterte:\n{r.stderr}"
