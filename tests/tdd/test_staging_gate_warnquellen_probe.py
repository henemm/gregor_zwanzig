"""TDD RED (#3852): Untergate ``_warnquellen_probe_gate`` in staging_gate.write_verdict.

SPEC: docs/specs/modules/warnquellen_zonenabdeckung.md -- hier AC-4..AC-9
(AC-1..AC-3, AC-10: tests/tdd/test_warnquellen_zonenabdeckung.py).

GEPRUEFTE SCHNITTSTELLE (existiert noch nicht -- deshalb rot):

  .claude/hooks/staging_gate.py
    WARNQUELLEN_PROBE_PATH: Path -- Modul-Attribut (wie FRONTEND_GATE_PATH),
      damit Tests auf eine echte Datei (fehlend / eigenes Probe-Modul) zeigen.
    SKIP_WARNQUELLEN_PROBE_VAR = "GZ_SKIP_WARNQUELLEN_PROBE" -- Notausgang, exakt "1".
    _warnquellen_probe_gate(changed, probe_result=None, probe_kwargs=None) -> int
      0 = durchlassen, 1 = blocken. Pflicht nur, wenn ein Pfad in ``changed``
      mit "src/services/official_alerts/" beginnt (None = konservativ beruehrt).
      Ergebnisform je Quelle {"status": "ok"|"unknown"|"error", "cells", "error"}.
    write_verdict() ruft das Untergate mit dem Aenderungssatz
      (_e2e_paths._git_diff_names gegen die Scope-Basis).

Kein Mock: injizierte Ergebnisse, echte Probe-Moduldateien in tmp_path, echte
Wegwerf-Git-Repos, nicht erreichbare URL (Discard-Port 9). monkeypatch nur fuer
Env, Pfad-Konstanten und das Neutralisieren fremder Untergates.
"""
from __future__ import annotations

import importlib.util
import io
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".claude" / "hooks"
FIXTURE_ZIP = (REPO_ROOT / "tests" / "fixtures" / "dwd_cap"
               / "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip")
DEAD_URL = "http://127.0.0.1:9/"
SKIP_VAR = "GZ_SKIP_WARNQUELLEN_PROBE"
PHANTOM = "199999999"

TOUCHED = ["src/services/official_alerts/dwd_cap.py", "docs/notiz.md"]
UNTOUCHED = ["src/services/trip_alert.py", "frontend/src/lib/Foo.svelte", "docs/notiz.md"]

UNKNOWN = {"dwd_cap": {"status": "unknown", "cells": [PHANTOM, "188888888"], "error": None}}
OK = {"dwd_cap": {"status": "ok", "cells": [], "error": None}}
ERROR = {"dwd_cap": {"status": "error", "cells": [], "error": "ConnectError: refused"}}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sg = _load("staging_gate_wqp", HOOKS_DIR / "staging_gate.py")


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    """Kein Notausgang aus der Umgebung; Warn-Journal in tmp_path (der echte
    Parser darf das Projekt-Journal nie beruehren)."""
    monkeypatch.delenv(SKIP_VAR, raising=False)
    from services.official_alerts import warn_egress

    monkeypatch.setattr(warn_egress, "WARN_CALLS_PATH_OVERRIDE", tmp_path / "journal.jsonl")


def _zip_mit_phantom() -> bytes:
    geocode = (b"<area><geocode><valueName>WARNCELLID</valueName>"
               b"<value>" + PHANTOM.encode() + b"</value></geocode>")
    out = io.BytesIO()
    with zipfile.ZipFile(FIXTURE_ZIP) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            dst.writestr(name, re.sub(rb"<area>", geocode, src.read(name)))
    return out.getvalue()


def _probe_datei(tmp_path: Path, status: str, marker: Path | None = None) -> Path:
    """Echtes kleines Probe-Modul: liefert ``status`` und vermerkt (optional)
    in ``marker``, dass probe() tatsaechlich lief."""
    cells = [PHANTOM] if status == "unknown" else []
    marker_code = (f"    Path({str(marker)!r}).write_text('gelaufen')\n" if marker else "")
    pfad = tmp_path / f"probe_{status}.py"
    pfad.write_text(
        "from pathlib import Path\n\n"
        "def probe(**kwargs):\n"
        f"{marker_code}"
        f"    return {{'dwd_cap': {{'status': {status!r}, 'cells': {cells!r}, 'error': None}}}}\n",
        encoding="utf-8",
    )
    return pfad


def _stderr(capsys) -> str:
    return capsys.readouterr().err


# --------------------------------------------------------------------------- #
# Vertrag
# --------------------------------------------------------------------------- #

def test_ac9_notausgang_variable_und_probe_pfad_sind_modul_attribute():
    """AC-8/AC-9: Notausgang-Name exakt GZ_SKIP_WARNQUELLEN_PROBE; Probe-Pfad ist
    ein Modul-Attribut und zeigt per Default auf .claude/tools/warnquellen_probe.py."""
    assert sg.SKIP_WARNQUELLEN_PROBE_VAR == SKIP_VAR
    assert Path(sg.WARNQUELLEN_PROBE_PATH).resolve() == (
        REPO_ROOT / ".claude" / "tools" / "warnquellen_probe.py").resolve()


# --------------------------------------------------------------------------- #
# AC-4: unbekannte Zelle blockt
# --------------------------------------------------------------------------- #

def test_ac4_unbekannte_zelle_blockt_mit_zellliste_und_notausgang(capsys):
    """AC-4: Aenderungssatz beruehrt official_alerts, Probe meldet unbekannte
    Zellen -> 1; stderr nennt jede Zelle und den Notausgang."""
    rc = sg._warnquellen_probe_gate(TOUCHED, probe_result=UNKNOWN)
    err = _stderr(capsys)

    assert rc == 1
    assert PHANTOM in err and "188888888" in err, err
    assert SKIP_VAR in err, err


def test_ac4_echter_probe_lauf_mit_phantom_feed_blockt(capsys):
    """AC-4: echtes Probe-Werkzeug (Default-Pfad) mit Feed, der eine unbekannte
    Zelle traegt -> 1, Zelle in stderr (ein Fehler wie #3848 wird gefangen)."""
    rc = sg._warnquellen_probe_gate(TOUCHED, probe_kwargs={"feed_bytes": _zip_mit_phantom()})
    err = _stderr(capsys)

    assert rc == 1
    assert PHANTOM in err, err


def test_ac4_unbekannter_aenderungssatz_gilt_als_beruehrt(tmp_path, monkeypatch, capsys):
    """AC-4 (konservativ wie das Telegram-Gate): changed=None (Diff
    fehlgeschlagen) -> Probe laeuft, Befund blockt."""
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown", marker))

    rc = sg._warnquellen_probe_gate(None)

    assert rc == 1
    assert marker.exists(), "Probe lief bei unbekanntem Aenderungssatz nicht"


# --------------------------------------------------------------------------- #
# AC-5: sauberer Feed laesst durch
# --------------------------------------------------------------------------- #

def test_ac5_sauberes_ergebnis_laesst_durch(capsys):
    """AC-5: Aenderungssatz beruehrt official_alerts, Probe sauber -> 0."""
    assert sg._warnquellen_probe_gate(TOUCHED, probe_result=OK) == 0


def test_ac5_echter_probe_lauf_mit_aufzeichnung_laesst_durch(capsys):
    """AC-5: echtes Probe-Werkzeug mit der Aufzeichnung vom 13.12. -> 0, ohne
    Warnung 'nicht erbracht'."""
    rc = sg._warnquellen_probe_gate(TOUCHED, probe_kwargs={"feed_bytes": FIXTURE_ZIP.read_bytes()})
    err = _stderr(capsys)

    assert rc == 0, err
    assert "nicht erbracht" not in err.lower()


# --------------------------------------------------------------------------- #
# AC-6: Aenderungssatz ohne official_alerts -> keine Probe
# --------------------------------------------------------------------------- #

def test_ac6_ohne_bezug_kein_abruf_keine_warnung(capsys):
    """AC-6: Aenderungssatz ohne official_alerts, Probe zeigte auf eine nicht
    erreichbare URL -> 0 und KEINE Warnung (also kein Abruf)."""
    rc = sg._warnquellen_probe_gate(UNTOUCHED, probe_kwargs={"url": DEAD_URL, "timeout": 1})
    err = _stderr(capsys)

    assert rc == 0
    assert err == "", f"Probe lief trotz fehlendem Bezug: {err}"


def test_ac6_ohne_bezug_wird_probe_nicht_aufgerufen(tmp_path, monkeypatch):
    """AC-6: Probe-Modul, das Befund meldet und seinen Aufruf in einer Datei
    vermerkt -> ohne Bezug 0 und kein Vermerk; aehnliche Pfade ausserhalb
    src/services/official_alerts/ zaehlen nicht."""
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown", marker))

    changed = [*UNTOUCHED, "tests/tdd/test_official_alerts_x.py",
               "docs/specs/modules/src/services/official_alerts/x.md"]
    assert sg._warnquellen_probe_gate(changed) == 0
    assert not marker.exists(), "Probe lief ohne Bezug zu src/services/official_alerts/"


def test_ac6_leerer_aenderungssatz_laesst_ohne_probe_durch(tmp_path, monkeypatch):
    """AC-6: leerer (erfolgreicher) Diff ist kein Bezug -> 0, Probe nicht gelaufen."""
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown", marker))

    assert sg._warnquellen_probe_gate([]) == 0
    assert not marker.exists()


# --------------------------------------------------------------------------- #
# AC-7: Abruffehler -> laute Warnung, kein Block
# --------------------------------------------------------------------------- #

def test_ac7_nicht_erreichbarer_feed_warnt_laut_ohne_block(capsys):
    """AC-7: echtes Probe-Werkzeug gegen nicht erreichbare URL -> 0, stderr
    meldet, dass die Zonenpruefung nicht erbracht wurde."""
    rc = sg._warnquellen_probe_gate(TOUCHED, probe_kwargs={"url": DEAD_URL, "timeout": 1})
    err = _stderr(capsys)

    assert rc == 0
    assert "nicht erbracht" in err.lower(), err


def test_ac7_injizierter_abruffehler_warnt_ohne_block(capsys):
    """AC-7: injiziertes Ergebnis status error -> 0 mit Warnung 'nicht erbracht'."""
    rc = sg._warnquellen_probe_gate(TOUCHED, probe_result=ERROR)
    err = _stderr(capsys)

    assert rc == 0
    assert "nicht erbracht" in err.lower(), err


# --------------------------------------------------------------------------- #
# AC-8: Probe-Modul nicht ladbar -> fail-soft
# --------------------------------------------------------------------------- #

def test_ac8_fehlendes_probe_modul_laesst_mit_warnung_durch(tmp_path, monkeypatch, capsys):
    """AC-8: WARNQUELLEN_PROBE_PATH zeigt auf eine nicht vorhandene Datei -> 0,
    Warnung in stderr (#1558 AC-8: ein kaputtes Gate sperrt nie alles)."""
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", tmp_path / "gibt_es_nicht.py")

    rc = sg._warnquellen_probe_gate(TOUCHED)
    err = _stderr(capsys)

    assert rc == 0
    assert "WARN" in err, err


def test_ac8_kaputtes_probe_modul_laesst_mit_warnung_durch(tmp_path, monkeypatch, capsys):
    """AC-8: Probe-Modul mit echtem Syntaxfehler -> 0, Warnung in stderr."""
    kaputt = tmp_path / "kaputt.py"
    kaputt.write_text("def probe(:\n", encoding="utf-8")
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", kaputt)

    rc = sg._warnquellen_probe_gate(TOUCHED)
    err = _stderr(capsys)

    assert rc == 0
    assert "WARN" in err, err


# --------------------------------------------------------------------------- #
# AC-9: Notausgang exakt "1"
# --------------------------------------------------------------------------- #

def test_ac9_notausgang_eins_ueberspringt_laut(monkeypatch, tmp_path, capsys):
    """AC-9: GZ_SKIP_WARNQUELLEN_PROBE=1 bei Befund-Probe -> 0, laute Warnung
    'uebersprungen/ungeprueft' mit Variablennamen; Probe laeuft nicht."""
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown", marker))
    monkeypatch.setenv(SKIP_VAR, "1")

    rc = sg._warnquellen_probe_gate(TOUCHED)
    err = _stderr(capsys).lower()

    assert rc == 0
    assert SKIP_VAR.lower() in err, err
    assert any(w in err for w in ("übersprungen", "uebersprungen", "ungeprüft", "ungeprueft")), err


@pytest.mark.parametrize("wert", ["0", "true", "yes", " 1", ""])
def test_ac9_andere_werte_sind_wirkungslos(monkeypatch, tmp_path, wert):
    """AC-9: jeder andere Wert als exakt "1" ist wirkungslos -> Befund blockt (1)."""
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown"))
    monkeypatch.setenv(SKIP_VAR, wert)

    assert sg._warnquellen_probe_gate(TOUCHED) == 1


# --------------------------------------------------------------------------- #
# write_verdict bindet das Untergate ein (AC-4, AC-5, AC-6 ueber den echten Weg)
# --------------------------------------------------------------------------- #

def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True, check=True)
    return r.stdout.strip()


def _commit(repo: Path, rel: str, msg: str) -> str:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"# {msg}\n")
    _git(repo, "add", rel)
    _git(repo, "-c", "user.email=t@example.invalid", "-c", "user.name=T", "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def wegwerf_repo(tmp_path, monkeypatch):
    """Wegwerf-Repo als REPO_DIR; fremde Untergate (Telegram) neutralisiert.
    Das Frontend-Gate springt bei Backend-Scope ohnehin nicht an."""
    repo = tmp_path / "wegwerf-repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    monkeypatch.setattr(sg, "REPO_DIR", repo)
    monkeypatch.setattr(sg, "_telegram_live_gate", lambda: 0)
    return repo


def _verdict(tmp_path: Path) -> int:
    findings = tmp_path / "findings.json"
    findings.write_text("[]")
    return sg.write_verdict("VERIFIED: Warnquellen-Probe", findings, langs=["de", "en"])


def test_write_verdict_blockt_bei_befund_in_official_alerts(tmp_path, wegwerf_repo, monkeypatch, capsys):
    """AC-4 ueber write_verdict: Commit in src/services/official_alerts/ (zwei
    Commits zurueck, Scope-Basis = Marker), Probe-Modul meldet unbekannte Zelle
    -> rc 1, kein Nachweis-Artefakt, Zelle in stderr."""
    base = _commit(wegwerf_repo, "README.md", "A start")
    _commit(wegwerf_repo, "src/services/official_alerts/dwd_cap.py", "B warnquelle")
    _commit(wegwerf_repo, "docs/notiz.md", "C nur doku")
    sg._e2e_paths.write_last_gate_scope(wegwerf_repo, base)
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown"))

    rc = _verdict(tmp_path)
    err = _stderr(capsys)

    assert rc == 1, err
    assert not sg._commit_e2e_path().exists(), "Nachweis trotz unbekannter Warnzelle geschrieben"
    assert PHANTOM in err, err


def test_write_verdict_schreibt_nachweis_bei_sauberer_probe(tmp_path, wegwerf_repo, monkeypatch):
    """AC-5 ueber write_verdict: official_alerts beruehrt, Probe sauber -> rc 0
    und Nachweis-Artefakt vorhanden; die Probe lief tatsaechlich."""
    _commit(wegwerf_repo, "README.md", "A start")
    _commit(wegwerf_repo, "src/services/official_alerts/dwd_cap.py", "B warnquelle")
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "ok", marker))

    rc = _verdict(tmp_path)

    assert rc == 0
    assert sg._commit_e2e_path().exists()
    assert marker.exists(), "write_verdict hat die Warnquellen-Probe nicht aufgerufen"


def test_write_verdict_ohne_bezug_ruft_probe_nicht(tmp_path, wegwerf_repo, monkeypatch):
    """AC-6 ueber write_verdict: Backend-Commit ausserhalb official_alerts, Probe
    wuerde blocken -> rc 0, Nachweis geschrieben, Probe nicht gelaufen."""
    _commit(wegwerf_repo, "README.md", "A start")
    _commit(wegwerf_repo, "src/services/trip_alert.py", "B anderes backend")
    marker = tmp_path / "probe_lief"
    monkeypatch.setattr(sg, "WARNQUELLEN_PROBE_PATH", _probe_datei(tmp_path, "unknown", marker))

    rc = _verdict(tmp_path)

    assert rc == 0
    assert sg._commit_e2e_path().exists()
    assert not marker.exists()
