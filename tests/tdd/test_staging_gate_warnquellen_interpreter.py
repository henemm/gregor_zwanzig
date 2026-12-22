"""#3852: Probe-Untergate unabhaengig vom aufrufenden Python.

``/e2e-verify`` ruft ``staging_gate.py --write-verdict`` mit dem System-``python3``
auf, dem die Projektabhaengigkeiten (httpx, ``src/``) fehlen. Ohne Rueckfall
griffe dort immer der fail-soft-Pfad (AC-8) und das Gate bloeckte nie (AC-4 nur
Schein). Geprueft wird deshalb in einem ECHTEN Interpreter ohne Projekt-
Pakete: dieselbe Python-Binary mit ``-S`` (ohne site-packages, also ohne
httpx). Das Gate muss die Probe dann mit dem Projekt-Interpreter als
Unterprozess starten und den Befund auswerten.

Kein Mock: echte Unterprozesse, echte Fixture-ZIP, kein Netz (``--feed-file``).
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STAGING_GATE = REPO_ROOT / ".claude" / "hooks" / "staging_gate.py"
FIXTURE_ZIP = (REPO_ROOT / "tests" / "fixtures" / "dwd_cap"
               / "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip")
PHANTOM = "199999999"
SKIP_VAR = "GZ_SKIP_WARNQUELLEN_PROBE"

# Laeuft im Interpreter OHNE Projekt-Pakete: laedt das Gate aus der Datei und
# ruft das Untergate mit dem Feed aus argv[2]; optional anderer Probe-Pfad.
_GATE_AUFRUF = """
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("sg_ohne_venv", sys.argv[1])
sg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sg)
if len(sys.argv) > 3:
    sg.WARNQUELLEN_PROBE_PATH = Path(sys.argv[3])
sys.exit(sg._warnquellen_probe_gate(
    ["src/services/official_alerts/dwd_cap.py"],
    probe_kwargs={"feed_bytes": Path(sys.argv[2]).read_bytes()}))
"""


def _ohne_projekt_pakete(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != SKIP_VAR}
    return subprocess.run([sys.executable, "-S", *args], capture_output=True, text=True,
                          env=env, cwd=str(REPO_ROOT), timeout=300)


def _gate_ohne_projekt_pakete(feed: Path, probe_pfad: Path | None = None):
    extra = [str(probe_pfad)] if probe_pfad is not None else []
    return _ohne_projekt_pakete("-c", _GATE_AUFRUF, str(STAGING_GATE), str(feed), *extra)


def _phantom_zip(tmp_path: Path) -> Path:
    geocode = (b"<area><geocode><valueName>WARNCELLID</valueName>"
               b"<value>" + PHANTOM.encode() + b"</value></geocode>")
    out = io.BytesIO()
    with zipfile.ZipFile(FIXTURE_ZIP) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            dst.writestr(name, re.sub(rb"<area>", geocode, src.read(name)))
    pfad = tmp_path / "phantom.zip"
    pfad.write_bytes(out.getvalue())
    return pfad


def test_vorbedingung_interpreter_ohne_httpx():
    """Der Pruef-Interpreter hat wirklich keine Projekt-Pakete (wie System-python3)."""
    proc = _ohne_projekt_pakete("-c", "import httpx")
    assert proc.returncode != 0, "Vorbedingung: httpx im -S-Interpreter importierbar"


def test_ohne_projekt_pakete_blockt_unbekannte_zelle(tmp_path):
    """AC-4 im Interpreter ohne httpx: Feed mit Phantom-Zelle -> 1, Zelle in stderr
    (kein stilles fail-soft)."""
    proc = _gate_ohne_projekt_pakete(_phantom_zip(tmp_path))

    assert proc.returncode == 1, proc.stderr
    assert PHANTOM in proc.stderr, proc.stderr
    assert "nicht ladbar" not in proc.stderr


def test_ohne_projekt_pakete_sauberer_feed_laesst_durch():
    """AC-5 im Interpreter ohne httpx: Aufzeichnung -> 0, ohne Warnung."""
    proc = _gate_ohne_projekt_pakete(FIXTURE_ZIP)

    assert proc.returncode == 0, proc.stderr
    assert "nicht erbracht" not in proc.stderr.lower()
    assert "nicht ladbar" not in proc.stderr


def test_ohne_projekt_pakete_fehlende_probe_bleibt_fail_soft(tmp_path):
    """AC-8 bleibt: fehlt die Probe-Datei, kein Unterprozess-Rueckfall -> 0 mit WARN."""
    proc = _gate_ohne_projekt_pakete(_phantom_zip(tmp_path), tmp_path / "gibt_es_nicht.py")

    assert proc.returncode == 0, proc.stderr
    assert "WARN" in proc.stderr, proc.stderr
