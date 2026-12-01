"""Einsammel-Waechter gegen Umgebungs-Lecks zwischen Testmodulen (Issue #3582).

SPEC: docs/specs/modules/env_sammel_waechter_3582.md (AC-1 bis AC-6).

Root Cause: acht Testmodule schreiben beim IMPORT (= beim Einsammeln, auch wenn
sie per Marker deselektiert sind) ``.env``-Werte dauerhaft nach ``os.environ``.
Auf dem Server traf so ``GZ_PUBLIC_HOST`` den Inbound-Golden-Fall ``weitere``.

Alle Faelle laufen als ECHTER Subprozess-Testlauf mit echten Sondenmodulen und
dem echten Plugin (kein Mock). Je Fall belegt eine Positivkontrolle OHNE Plugin,
dass die Sonde das Leck wirklich erzeugt.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_TESTS_DIR = _REPO_ROOT / "tests"
_PLUGIN = "_env_sammel_waechter"
_SONDEN = ("GZ_LECK_SONDE", "GZ_SONDE_VOR", "GZ_SONDE_WEG", "GZ_SONDE_SKIP")


def _env(extra_pythonpath: Path | None = None, **setzen: str) -> dict:
    env = os.environ.copy()
    for key in (*_SONDEN, "PYTEST_ADDOPTS", "PYTEST_CURRENT_TEST", "GZ_PUBLIC_HOST"):
        env.pop(key, None)
    teile = [str(_TESTS_DIR), str(_REPO_ROOT), str(_REPO_ROOT / "src")]
    if extra_pythonpath is not None:
        teile.insert(0, str(extra_pythonpath))
    env["PYTHONPATH"] = os.pathsep.join(teile)
    env.update(setzen)
    return env


def _sonden_lauf(tmp_path: Path, dateien: list[str], *, plugin: bool,
                 extra: tuple[str, ...] = (), **setzen: str) -> subprocess.CompletedProcess:
    """Testlauf in ``tmp_path`` (kein conftest, keine Projekt-Config), feste Reihenfolge."""
    args = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:xdist",
            "-p", "no:randomly", "-q", "-rA", *extra]
    if plugin:
        args += ["-p", _PLUGIN]
    args += dateien
    return subprocess.run(args, cwd=str(tmp_path), env=_env(tmp_path, **setzen),
                          capture_output=True, text=True, timeout=90)


def _schreibe(tmp_path: Path, name: str, text: str) -> str:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return name


_MODUL_A = """\
import os
os.environ["GZ_LECK_SONDE"] = "geleakt"

def test_a_sieht_eigenen_wert():
    assert os.environ.get("GZ_LECK_SONDE") == "geleakt"
"""

_MODUL_B = """\
import os

def test_b_sieht_fremden_wert_nicht():
    assert "GZ_LECK_SONDE" not in os.environ, os.environ.get("GZ_LECK_SONDE")
"""


# ---------------------------------------------------------------------------
# AC-1: eigener Wert im eigenen Modul sichtbar, im Folgemodul nicht
# ---------------------------------------------------------------------------


@pytest.mark.timeout(120)  # zwei Subprozess-Testlaeufe, je bis 90 s
def test_ac1_import_wert_bleibt_im_eigenen_modul(tmp_path):
    a = _schreibe(tmp_path, "test_a_setzt.py", _MODUL_A)
    b = _schreibe(tmp_path, "test_b_folgt.py", _MODUL_B)

    ohne = _sonden_lauf(tmp_path, [a, b], plugin=False)
    assert ohne.returncode == 1 and "1 failed, 1 passed" in ohne.stdout, (
        "Positivkontrolle: ohne Waechter muss das Folgemodul das Leck sehen:\n"
        + ohne.stdout[-3000:] + ohne.stderr[-2000:])

    mit = _sonden_lauf(tmp_path, [a, b], plugin=True)
    assert mit.returncode == 0 and "2 passed" in mit.stdout, (
        "AC-1: mit Waechter sieht Modul A seinen Wert, Modul B nicht:\n"
        + mit.stdout[-3000:] + mit.stderr[-2000:])


# ---------------------------------------------------------------------------
# AC-2: geaenderter / geloeschter Bestandswert ist fuer andere Module zurueck
# ---------------------------------------------------------------------------

_MODUL_AENDERT = """\
import os
os.environ["GZ_SONDE_VOR"] = "neu"
del os.environ["GZ_SONDE_WEG"]

def test_sieht_eigene_aenderung():
    assert os.environ.get("GZ_SONDE_VOR") == "neu"
    assert "GZ_SONDE_WEG" not in os.environ
"""

_MODUL_PRUEFT_BESTAND = """\
import os

def test_sieht_ausgangswerte():
    assert os.environ.get("GZ_SONDE_VOR") == "alt", os.environ.get("GZ_SONDE_VOR")
    assert os.environ.get("GZ_SONDE_WEG") == "da", "geloeschte Variable fehlt"
"""


@pytest.mark.timeout(120)  # zwei Subprozess-Testlaeufe, je bis 90 s
def test_ac2_geaenderte_und_geloeschte_werte_kommen_zurueck(tmp_path):
    a = _schreibe(tmp_path, "test_a_aendert.py", _MODUL_AENDERT)
    b = _schreibe(tmp_path, "test_b_bestand.py", _MODUL_PRUEFT_BESTAND)
    vorbelegt = {"GZ_SONDE_VOR": "alt", "GZ_SONDE_WEG": "da"}

    ohne = _sonden_lauf(tmp_path, [a, b], plugin=False, **vorbelegt)
    assert ohne.returncode == 1, "Positivkontrolle: ohne Waechter bleibt die Aenderung:\n" + ohne.stdout[-3000:]

    mit = _sonden_lauf(tmp_path, [a, b], plugin=True, **vorbelegt)
    assert mit.returncode == 0 and "2 passed" in mit.stdout, (
        "AC-2: Folgemodul muss Ausgangswert und geloeschte Variable wiedersehen:\n"
        + mit.stdout[-3000:] + mit.stderr[-2000:])


# ---------------------------------------------------------------------------
# AC-3: import-zeitliche skipif-Bedingungen sehen den Import-Wert
# ---------------------------------------------------------------------------

_MODUL_SKIP = """\
import os
import pytest
os.environ["GZ_SONDE_SKIP"] = "1"

@pytest.mark.skipif(os.environ.get("GZ_SONDE_SKIP") == "1", reason="sonde gesetzt")
def test_wird_uebersprungen():
    raise AssertionError("haette uebersprungen werden muessen")

@pytest.mark.skipif(os.environ.get("GZ_SONDE_SKIP") != "1", reason="sonde fehlt")
def test_laeuft_und_sieht_wert():
    assert os.environ.get("GZ_SONDE_SKIP") == "1"
"""


@pytest.mark.timeout(120)  # zwei Subprozess-Testlaeufe, je bis 90 s
def test_ac3_skipif_beim_import_unveraendert(tmp_path):
    a = _schreibe(tmp_path, "test_skip_sonde.py", _MODUL_SKIP)
    for plugin in (False, True):
        lauf = _sonden_lauf(tmp_path, [a], plugin=plugin)
        assert lauf.returncode == 0 and "1 passed, 1 skipped" in lauf.stdout, (
            f"AC-3 (plugin={plugin}): skipif muss den Import-Wert sehen:\n"
            + lauf.stdout[-3000:] + lauf.stderr[-2000:])


# ---------------------------------------------------------------------------
# AC-4: --collect-only und Importfehler hinterlassen nichts
# ---------------------------------------------------------------------------

_MODUL_FEHLER = """\
import os
os.environ["GZ_SONDE_VOR"] = "vom-fehlermodul"
raise RuntimeError("Sonde: Importfehler nach Env-Aenderung")
"""

_ENDPRUEFUNG = """\
import os

def pytest_sessionfinish(session):
    with open(os.environ["GZ_SONDE_AUSGABE"], "w", encoding="utf-8") as f:
        f.write("LECK=%s|VOR=%s" % (os.environ.get("GZ_LECK_SONDE", ""),
                                   os.environ.get("GZ_SONDE_VOR", "")))
"""


@pytest.mark.timeout(120)  # zwei Subprozess-Testlaeufe, je bis 90 s
def test_ac4_collect_only_und_importfehler_ohne_rest(tmp_path):
    a = _schreibe(tmp_path, "test_a_setzt.py", _MODUL_A)
    f = _schreibe(tmp_path, "test_f_fehler.py", _MODUL_FEHLER)
    _schreibe(tmp_path, "sonde_endpruefung.py", _ENDPRUEFUNG)
    ausgabe = tmp_path / "rest.txt"
    extra = ("--collect-only", "-p", "sonde_endpruefung")

    ohne = _sonden_lauf(tmp_path, [a, f], plugin=False, extra=extra,
                        GZ_SONDE_AUSGABE=str(ausgabe), GZ_SONDE_VOR="alt")
    assert ausgabe.read_text() == "LECK=geleakt|VOR=vom-fehlermodul", (
        "Positivkontrolle: ohne Waechter bleiben beide Werte:\n" + ohne.stdout[-3000:])

    ausgabe.unlink()
    mit = _sonden_lauf(tmp_path, [a, f], plugin=True, extra=extra,
                       GZ_SONDE_AUSGABE=str(ausgabe), GZ_SONDE_VOR="alt")
    assert "Importfehler" in mit.stdout + mit.stderr, "Sonde muss den Importfehler ausloesen"
    assert ausgabe.read_text() == "LECK=|VOR=alt", (
        "AC-4: nach Einsammeln/Importfehler darf keine Aenderung verbleiben:\n"
        + ausgabe.read_text() + "\n" + mit.stdout[-3000:])


# ---------------------------------------------------------------------------
# AC-5: echter Golden-Fall ``weitere`` trotz GZ_PUBLIC_HOST-Leck eines Fremdmoduls
# ---------------------------------------------------------------------------

_MODUL_HOST = """\
import os
os.environ["GZ_PUBLIC_HOST"] = "https://sonde-host.example"

def test_sonde_host():
    assert os.environ["GZ_PUBLIC_HOST"] == "https://sonde-host.example"
"""


@pytest.mark.timeout(240)  # Subprozess-Testlauf mit echtem Golden-Fall, bis 200 s
def test_ac5_golden_weitere_trotz_fremdem_host_leck(tmp_path):
    sonde = tmp_path / "test_aaa_host_sonde.py"
    sonde.write_text(_MODUL_HOST, encoding="utf-8")
    golden = "tests/golden/test_inbound_golden.py::test_deutsch_byte_gleich"
    lauf = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:xdist",
         "-p", "no:randomly", "-q", "-rA", "--rootdir", str(_REPO_ROOT),
         str(sonde), golden],
        cwd=str(_REPO_ROOT), env=_env(), capture_output=True, text=True, timeout=200,
    )
    assert lauf.returncode == 0 and "3 passed" in lauf.stdout, (
        "AC-5: Golden 'weitere' muss trotz GZ_PUBLIC_HOST aus einem vorher "
        "eingesammelten Modul byte-gleich bleiben:\n" + lauf.stdout[-4000:] + lauf.stderr[-2000:])


# ---------------------------------------------------------------------------
# AC-6: Zeitlimit der Subprozess-Tests in test_issue_1014_live_optin.py
# ---------------------------------------------------------------------------


def _timeout_marker(funktion) -> float | None:
    for mark in getattr(funktion, "pytestmark", []):
        if mark.name == "timeout":
            return float(mark.args[0])
    return None


def test_ac6_subprozess_tests_haben_passendes_zeitlimit(request):
    from tests.tdd import test_issue_1014_live_optin as optin

    ohne_optin = _timeout_marker(optin.test_without_optin_all_live_tests_skip_and_env_unchanged)
    nur_import = _timeout_marker(optin.test_module_import_alone_sets_no_telegram_env_vars)
    assert ohne_optin is not None and ohne_optin > 240, (
        f"AC-6: Zeitlimit muss ueber dem inneren Subprozess-Timeout 240 s liegen, ist {ohne_optin}")
    assert nur_import is not None and nur_import > 60, (
        f"AC-6: Zeitlimit muss ueber dem inneren Subprozess-Timeout 60 s liegen, ist {nur_import}")
    assert str(request.config.getini("timeout")) == "30", "AC-6: globaler Timeout bleibt 30 s"
