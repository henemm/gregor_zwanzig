"""
TDD RED: Tests fuer staging_gate.py (Issue #521 — Staging Validator Agent).

Mocks sind in diesem Projekt VERBOTEN. Alle Tests laufen gegen das echte Script.
staging_gate.py existiert noch nicht — alle Tests muessen FAIL sein (RED Phase).

Getestete ACs:
  AC-2: verified_commit + staging_verdict in e2e_verified.json nach Write-Verdict
  AC-3: verified_commit != HEAD → --check exit 1
  AC-4: staging_verdict != VERIFIED → --check exit 1
  AC-5: GZ_SKIP_E2E_GATE=1 → --check exit 0 + Warn-Log
  AC-6: BROKEN → kein VERIFIED-Artefakt geschrieben
  AC-7: docs-only scope → --check exit 0
"""

import contextlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path


# Issue #1096 / #1327: repo-relative Auflösung statt Hauptrepo-Hartkodierung —
# Hook-Kopien kommen aus dem AKTUELLEN Arbeitsverzeichnis (Worktree), nicht
# aus dem Hauptrepo hartkodiert (Muster test_issue_916_gate_scope_marker.py,
# test_staging_gate_verdict_merge.py:31-32). Ein hartkodierter Hauptrepo-Pfad
# würde bei Worktree-Isolation die UNVERÄNDERTE Hauptrepo-Kopie testen statt
# der hier tatsächlich bearbeiteten Datei (#1327/#1228 Fix 3/Fix 4 blieben
# sonst rot, obwohl staging_gate.py korrekt gefixt ist).
_REPO_ROOT = Path(__file__).resolve().parents[2]
_HOOKS_SRC = _REPO_ROOT / ".claude" / "hooks"

STAGING_GATE = _HOOKS_SRC / "staging_gate.py"
# #1196 Klasse C Teil 4: derselbe Fehler wie oben (Kommentar #1096/#1327)
# war hier stehengeblieben -- REPO_DIR trug noch den hartkodierten
# Hauptrepo-Pfad und riss auf dem CI-Runner (und in jedem Worktree ohne
# /home/hem/gregor_zwanzig) mit FileNotFoundError ab, bevor irgendein
# Gate-Verhalten geprueft wurde. _REPO_ROOT (testdatei-relativ) ist dieselbe
# echte Git-Arbeitskopie -- die git-Befehle unten (HEAD, ls-files) liefern
# hier dieselbe Antwort wie im Hauptrepo.
REPO_DIR = _REPO_ROOT


def _head_sha() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True, text=True, cwd=REPO_DIR
    )
    return result.stdout.strip()


@contextlib.contextmanager
def _telegram_nachweis_fuer_head():
    """#1196 Klasse C Teil 4 / #2541: write_verdict() ruft IMMER das Telegram-
    Live-Gate (#686) auf (GZ_SKIP_E2E_GATE wirkt hier nicht). Es prueft die
    ECHTE Commit-Historie von REPO_DIR (HEAD~1..HEAD) und verlangt, falls
    Telegram-Pfade beruehrt sind, einen commit-gebundenen Nachweis
    ``.claude/e2e_telegram_live/<HEAD>.json`` (die Env-Variable
    GZ_TELEGRAM_TEST_CHAT_ID genuegt seit #2541 nicht mehr). Diese Datei testet
    nicht das Telegram-Gate selbst; ohne Nachweis waere das Ergebnis vom
    zufaelligen Zustand der Projekthistorie abhaengig.

    Fuer die Dauer des Aufrufs wird ein gueltiger Nachweis angelegt -- NUR wenn
    keiner existiert (ein echter Nachweis wird nie ueberschrieben oder
    geloescht). Prozessuebergreifend sicher (pytest-xdist): fcntl.flock auf eine
    Sperrdatei, Referenzzaehler + Eigentumsvermerk in einer Zustandsdatei. Erst
    der letzte Nutzer entfernt den selbst angelegten Nachweis (und den selbst
    angelegten Ordner). Sperr- und Zustandsdatei liegen ausserhalb des Repos
    (Temp-Verzeichnis, nach Repo+HEAD benannt), damit das Entfernen des
    Nachweisordners nie unter einer wartenden Sperre passiert.
    """
    import fcntl
    import hashlib
    import tempfile

    sha = _head_sha()
    if not sha:
        yield
        return
    ordner = REPO_DIR / ".claude" / "e2e_telegram_live"
    datei = ordner / f"{sha}.json"
    schluessel = hashlib.sha256(f"{REPO_DIR}:{sha}".encode()).hexdigest()[:16]
    basis = Path(tempfile.gettempdir()) / f"gz_tg_nachweis_{schluessel}"
    lock_pfad = Path(str(basis) + ".lock")
    zustand = Path(str(basis) + ".state.json")

    def _lesen() -> dict:
        try:
            return json.loads(zustand.read_text())
        except (OSError, ValueError):
            return {"count": 0, "owner": False, "ordner_neu": False}

    with open(lock_pfad, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            st = _lesen()
            if st["count"] <= 0:
                st = {"count": 0, "owner": False, "ordner_neu": False}
                if not datei.exists():
                    spec = importlib.util.spec_from_file_location(
                        "_e2e_telegram_live_2541_gate_test",
                        _HOOKS_SRC / "e2e_telegram_live.py")
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    soll = mod.SOLL_TESTS
                    st["ordner_neu"] = not ordner.exists()
                    ordner.mkdir(parents=True, exist_ok=True)
                    datei.write_text(json.dumps({
                        "commit": sha, "passed": len(soll), "skipped": 0,
                        "failures": 0, "errors": 0, "tests": list(soll),
                        "finished_at": datetime.now(timezone.utc).isoformat()}))
                    st["owner"] = True
            st["count"] += 1
            zustand.write_text(json.dumps(st))
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    try:
        yield
    finally:
        with open(lock_pfad, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                st = _lesen()
                st["count"] -= 1
                if st["count"] <= 0:
                    if st.get("owner"):
                        datei.unlink(missing_ok=True)
                        if st.get("ordner_neu"):
                            try:
                                ordner.rmdir()
                            except OSError:
                                pass
                    zustand.unlink(missing_ok=True)
                else:
                    zustand.write_text(json.dumps(st))
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)


def _run_gate(args: list[str], env_extra: dict | None = None) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["GZ_ACTIVE_WORKFLOW"] = "issue-521-staging-validator"
    env["GZ_SKIP_WARNQUELLEN_PROBE"] = "1"  # #3852: Kern-Schicht ohne Live-Probe
    if env_extra:
        env.update(env_extra)
    with _telegram_nachweis_fuer_head():
        result = subprocess.run(
            ["python3", str(STAGING_GATE)] + args,
            capture_output=True, text=True,
            cwd=str(REPO_DIR), env=env
        )
    return result.returncode, result.stdout, result.stderr


def _write_e2e_json(tmp_path: Path, **overrides) -> Path:
    """Schreibt eine e2e_verified.json mit kontrollierten Inhalten."""
    data = {
        "verified_commit": _head_sha(),
        "staging_verdict": "VERIFIED: alle ACs grün",
        "langs": ["de", "en"],
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "environment": "staging",
        "scope": "frontend-only",
        "checks": ["playwright_login", "ac_checks"],
        "feature_checks": ["AC-1: PASS", "AC-2: PASS"],
        "findings": [],
    }
    data.update(overrides)
    json_file = tmp_path / "e2e_verified.json"
    json_file.write_text(json.dumps(data, indent=2))
    return json_file


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                           capture_output=True, text=True)


def _setup_repo(tmp_path: Path) -> Path:
    """Standalone Git-Repo mit eigener .claude/hooks-Kopie (Worktree-sicher,
    Muster test_issue_916_gate_scope_marker.py::_setup_repo). Isoliert
    TestGateCheckModeB vom echten, beweglichen Hauptrepo (AC-5/AC-6)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "t@t.de")
    _git(repo, "config", "user.name", "Test")

    hooks = repo / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    for name in ("staging_gate.py", "prod_selftest.py", "_e2e_paths.py"):
        shutil.copy(_HOOKS_SRC / name, hooks / name)

    (repo / "README.md").write_text("# baseline\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "baseline")
    return repo


def _repo_head_sha(repo: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo,
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def _run_gate_in(repo: Path, args: list[str], env_extra: dict | None = None) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["GZ_ACTIVE_WORKFLOW"] = "issue-521-staging-validator"
    env["GZ_SKIP_WARNQUELLEN_PROBE"] = "1"  # #3852: Kern-Schicht ohne Live-Probe
    if env_extra:
        env.update(env_extra)
    result = subprocess.run(
        [sys.executable, str(repo / ".claude" / "hooks" / "staging_gate.py")] + args,
        capture_output=True, text=True, cwd=str(repo), env=env,
    )
    return result.returncode, result.stdout, result.stderr


def _write_e2e_json_in(repo: Path, tmp_path: Path, **overrides) -> Path:
    """Analog zu _write_e2e_json(), aber gegen den HEAD des Temp-Repos."""
    data = {
        "verified_commit": _repo_head_sha(repo),
        "staging_verdict": "VERIFIED: alle ACs grün",
        "langs": ["de", "en"],
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "environment": "staging",
        "scope": "frontend-only",
        "checks": ["playwright_login", "ac_checks"],
        "feature_checks": ["AC-1: PASS", "AC-2: PASS"],
        "findings": [],
    }
    data.update(overrides)
    json_file = tmp_path / "e2e_verified.json"
    json_file.write_text(json.dumps(data, indent=2))
    return json_file


class TestStagingGateScriptExists:
    """Das Script muss existieren, sonst schlagen alle anderen Tests aus dem falschen Grund fehl."""

    def test_staging_gate_script_exists(self):
        """AC-Grundlage: staging_gate.py muss vorhanden sein."""
        assert STAGING_GATE.exists(), (
            f"staging_gate.py nicht gefunden unter {STAGING_GATE}. "
            "Implementation fehlt noch (RED-Phase korrekt)."
        )

    def test_staging_gate_script_is_executable(self):
        """staging_gate.py muss syntaktisch korrekt sein."""
        result = subprocess.run(
            ["python3", "-c", f"import ast; ast.parse(open('{STAGING_GATE}').read())"],
            capture_output=True, text=True
        )
        assert result.returncode == 0, f"Syntaxfehler in staging_gate.py: {result.stderr}"


class TestGateCheckModeB:
    """Mode B: --check — aufgerufen von deploy-gregor-prod.sh (AC-3, AC-4, AC-5, AC-7).

    Issue #1096 (AC-5/AC-6): laeuft ausschliesslich gegen ein hermetisches
    Temp-Git-Repo (_setup_repo) statt gegen das echte, bewegliche Hauptrepo —
    sonst mutiert der Testlauf die echte .claude/last_gate_scope.json und wird
    instabil, sobald der Scope des Hauptrepos zufaellig auf docs-only steht.
    Tests ohne Scope-Erkennungs-Bezug erhalten einen expliziten
    --scope=backend, damit der docs-only-Skip-Zweig ihre eigentliche
    Pruefung nicht vor der Zeit greift.
    """

    def test_gate_blocks_when_file_missing(self, tmp_path, monkeypatch):
        """AC-3/AC-4: Fehlende e2e_verified.json → Exit 1."""
        repo = _setup_repo(tmp_path)
        nonexistent = str(tmp_path / "does_not_exist.json")
        rc, out, err = _run_gate_in(
            repo, ["--check", f"--e2e-path={nonexistent}", "--scope=backend"]
        )
        assert rc == 1, f"Erwartet Exit 1 bei fehlender Datei, bekam {rc}"
        combined = out + err
        assert any(w in combined.lower() for w in ["e2e_verified", "fehler", "error", "missing"]), (
            f"Fehlermeldung erwartet, bekam: {combined}"
        )

    def test_gate_blocks_when_commit_mismatch(self, tmp_path):
        """AC-3: verified_commit != HEAD → Exit 1."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(
            repo, tmp_path,
            verified_commit="0000000000000000000000000000000000000000"
        )
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 1, f"Erwartet Exit 1 bei falschem Commit, bekam {rc}"
        combined = out + err
        assert any(w in combined.lower() for w in ["zielstand", "passt nicht"]), (
            f"Hinweis auf Commit-Mismatch erwartet, bekam: {combined}"
        )

    def test_gate_blocks_when_verdict_broken(self, tmp_path):
        """AC-4: staging_verdict = BROKEN → Exit 1."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(
            repo, tmp_path,
            staging_verdict="BROKEN: AC-2 fehlgeschlagen"
        )
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 1, f"Erwartet Exit 1 bei BROKEN, bekam {rc}"

    def test_gate_blocks_when_verdict_ambiguous(self, tmp_path):
        """AC-4: staging_verdict = AMBIGUOUS → Exit 1 (kein stilles Durchlaufen)."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(
            repo, tmp_path,
            staging_verdict="AMBIGUOUS: Screenshot nicht auswertbar"
        )
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 1, f"Erwartet Exit 1 bei AMBIGUOUS, bekam {rc}"

    def test_gate_blocks_when_verdict_missing(self, tmp_path):
        """AC-4: staging_verdict fehlt komplett → Exit 1."""
        repo = _setup_repo(tmp_path)
        data = {
            "verified_commit": _repo_head_sha(repo),
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "environment": "staging",
        }
        json_file = tmp_path / "e2e_verified.json"
        json_file.write_text(json.dumps(data))
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 1, f"Erwartet Exit 1 bei fehlendem staging_verdict, bekam {rc}"

    def test_gate_blocks_when_stale(self, tmp_path):
        """AC-4/TTL: verified_at älter als 24h → Exit 1."""
        repo = _setup_repo(tmp_path)
        stale_time = datetime.now(timezone.utc) - timedelta(hours=25)
        json_file = _write_e2e_json_in(
            repo, tmp_path,
            verified_at=stale_time.isoformat()
        )
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 1, f"Erwartet Exit 1 bei abgelaufenem Artefakt, bekam {rc}"
        combined = out + err
        assert any(w in combined.lower() for w in ["alt", "stale", "abgelaufen", "24"]), (
            f"Hinweis auf abgelaufenes Artefakt erwartet, bekam: {combined}"
        )

    def test_gate_passes_when_verified_and_matching_commit(self, tmp_path):
        """AC-2/AC-3: Korrekter Commit + VERIFIED → Exit 0."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(repo, tmp_path)
        rc, out, err = _run_gate_in(repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"])
        assert rc == 0, (
            f"Erwartet Exit 0 bei korrektem Commit + VERIFIED, bekam {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )

    def test_gate_skip_env_allows_deploy_with_warning(self, tmp_path):
        """AC-5: GZ_SKIP_E2E_GATE=1 → Exit 0, aber Warn-Nachricht in Ausgabe."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(
            repo, tmp_path,
            verified_commit="0000000000000000000000000000000000000000"
        )
        rc, out, err = _run_gate_in(
            repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"],
            env_extra={"GZ_SKIP_E2E_GATE": "1"}
        )
        assert rc == 0, f"Erwartet Exit 0 bei GZ_SKIP_E2E_GATE=1, bekam {rc}"
        combined = out + err
        assert any(w in combined.lower() for w in ["warn", "skip", "override", "bypass", "ueberspring"]), (
            f"Warn-Hinweis erwartet bei GZ_SKIP_E2E_GATE=1, bekam: {combined}"
        )

    def test_gate_docs_only_scope_skips_check(self, tmp_path):
        """AC-7: scope=docs-only → Exit 0 ohne Gate-Block (auch wenn kein VERIFIED-Artefakt)."""
        repo = _setup_repo(tmp_path)
        nonexistent = str(tmp_path / "does_not_exist.json")
        rc, out, err = _run_gate_in(
            repo, ["--check", f"--e2e-path={nonexistent}", "--scope=docs-only"]
        )
        assert rc == 0, (
            f"Erwartet Exit 0 bei docs-only Scope, bekam {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )
        combined = out + err
        assert any(w in combined.lower() for w in ["docs", "skip", "ueberspring"]), (
            f"Docs-only-Hinweis erwartet, bekam: {combined}"
        )


class TestGateWriteVerdictModeA:
    """Mode A: --write-verdict — aufgerufen vom Staging Validator Agent (AC-2, AC-6)."""

    def test_write_verdict_verified_creates_file(self, tmp_path):
        """AC-2: --write-verdict VERIFIED schreibt e2e_verified.json mit verified_commit."""
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([
            {"ac": "AC-1", "status": "PASS", "url": "https://staging.gregor20.henemm.com/trips:AC-1", "evidence": "button gefunden"},
        ]))
        out_path = tmp_path / "e2e_verified.json"
        rc, out, err = _run_gate([
            "--write-verdict", "VERIFIED: 1/1 ACs grün", "--langs", "de,en", "--scope", "backend",
            "--findings-json", str(findings),
            "--e2e-path", str(out_path),
        ])
        assert rc == 0, f"Erwartet Exit 0 bei VERIFIED, bekam {rc}.\nstdout: {out}\nstderr: {err}"
        assert out_path.exists(), "e2e_verified.json wurde nicht geschrieben"
        data = json.loads(out_path.read_text())
        assert "verified_commit" in data, "verified_commit fehlt in geschriebener Datei"
        assert data["verified_commit"] == _head_sha(), (
            f"verified_commit soll HEAD-SHA sein, bekam: {data['verified_commit']}"
        )
        assert "staging_verdict" in data, "staging_verdict fehlt"
        assert data["staging_verdict"].startswith("VERIFIED"), (
            f"staging_verdict soll mit VERIFIED beginnen, bekam: {data['staging_verdict']}"
        )
        assert "findings" in data, "findings[] fehlt"
        assert isinstance(data["findings"], list), "findings muss eine Liste sein"

    def test_write_verdict_verified_includes_timestamp(self, tmp_path):
        """AC-2: e2e_verified.json enthält verified_at als ISO-Timestamp."""
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))
        out_path = tmp_path / "e2e_verified.json"
        _run_gate([
            "--write-verdict", "VERIFIED: smoke only", "--langs", "de,en", "--scope", "backend",
            "--findings-json", str(findings),
            "--e2e-path", str(out_path),
        ])
        assert out_path.exists()
        data = json.loads(out_path.read_text())
        assert "verified_at" in data, "verified_at fehlt"
        datetime.fromisoformat(data["verified_at"])

    def test_write_verdict_broken_returns_exit1(self, tmp_path):
        """AC-6: --write-verdict BROKEN → Exit 1."""
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([
            {"ac": "AC-1", "status": "FAIL", "url": "https://staging.gregor20.henemm.com/trips:AC-1", "evidence": "Element nicht gefunden"},
        ]))
        out_path = tmp_path / "e2e_verified.json"
        rc, out, err = _run_gate([
            "--write-verdict", "BROKEN: AC-1 fehlgeschlagen", "--langs", "de,en",
            "--findings-json", str(findings),
            "--e2e-path", str(out_path),
        ])
        assert rc == 1, f"Erwartet Exit 1 bei BROKEN, bekam {rc}"

    def test_write_verdict_broken_does_not_write_verified_artifact(self, tmp_path):
        """AC-6: Bei BROKEN wird KEIN VERIFIED-Artefakt geschrieben."""
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([
            {"ac": "AC-1", "status": "FAIL", "url": "https://staging.gregor20.henemm.com/trips:AC-1", "evidence": "button fehlt"},
        ]))
        out_path = tmp_path / "e2e_verified.json"
        _run_gate([
            "--write-verdict", "BROKEN: AC-1 fehlgeschlagen", "--langs", "de,en",
            "--findings-json", str(findings),
            "--e2e-path", str(out_path),
        ])
        if out_path.exists():
            data = json.loads(out_path.read_text())
            assert not data.get("staging_verdict", "").startswith("VERIFIED"), (
                "BROKEN-Lauf darf kein VERIFIED-Artefakt hinterlassen"
            )

    def test_write_verdict_ambiguous_returns_exit0(self, tmp_path):
        """AMBIGUOUS → Exit 0 (kein harter Block, aber kein VERIFIED)."""
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))
        out_path = tmp_path / "e2e_verified.json"
        rc, _, _ = _run_gate([
            "--write-verdict", "AMBIGUOUS: Screenshot nicht auswertbar", "--langs", "de,en", "--scope", "backend",
            "--findings-json", str(findings),
            "--e2e-path", str(out_path),
        ])
        assert rc == 0, f"AMBIGUOUS soll Exit 0 liefern, bekam {rc}"


class TestWriteVerdictScopeOverrideEntkoppelt:
    """#3856 (Adversary F-E1): Die --write-verdict-Tests oben geben
    ``--scope backend`` explizit mit, damit ihr Ergebnis nicht vom HEAD des
    echten Checkouts abhaengt. Dieser Test beweist, dass der Override WIRKT:
    Test-Repo mit festem Frontend-HEAD, Browser-Gate ohne Zugangsdaten."""

    def test_scope_backend_override_umgeht_browser_gate_bei_frontend_head(self, tmp_path):
        repo = _setup_repo(tmp_path)
        # Das echte Browser-Gate (samt Helfer) mitkopieren -- fehlt es, laeuft
        # staging_gate fail-soft durch und die Kopplung waere nicht pruefbar.
        hooks = repo / ".claude" / "hooks"
        for name in ("e2e_frontend_browser_gate.py", "design_fidelity_diff.py"):
            shutil.copy(_HOOKS_SRC / name, hooks / name)
        (repo / "frontend" / "src").mkdir(parents=True)
        (repo / "frontend" / "src" / "x.svelte").write_text("<p>x</p>\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "frontend change")

        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))
        # Zugangsdaten des Browser-Gates neutralisieren: leere Werte gewinnen
        # gegen das setdefault-Nachladen, die Staging-.env zeigt ins Leere.
        ohne_zugang = {
            "GZ_VALIDATOR_USER": "", "GZ_VALIDATOR_PASS": "",
            "GZ_AUTH_USER": "", "GZ_AUTH_PASS": "",
            "GZ_STAGING_ENV_PATH": str(tmp_path / "keine-staging.env"),
            "GZ_SKIP_FRONTEND_BROWSER_GATE": "0",
        }
        basis = [
            "--write-verdict", "VERIFIED: scope-override", "--langs", "de,en",
            "--findings-json", str(findings),
        ]

        # Gegenprobe: ohne Override leitet das Gate "Frontend" ab und blockt
        # mangels Zugangsdaten -- der Aufbau erzeugt die Kopplung wirklich.
        auto_path = tmp_path / "auto.json"
        rc_auto, out_a, err_a = _run_gate_in(
            repo, basis + ["--e2e-path", str(auto_path)], env_extra=ohne_zugang
        )
        assert rc_auto != 0, (
            f"Ohne --scope muss das Browser-Gate blocken, bekam Exit 0.\n"
            f"stdout: {out_a}\nstderr: {err_a}"
        )
        assert not auto_path.exists(), "Ohne --scope darf kein Verdict geschrieben werden"

        out_path = tmp_path / "e2e_verified.json"
        rc, out, err = _run_gate_in(
            repo, basis + ["--scope", "backend", "--e2e-path", str(out_path)],
            env_extra=ohne_zugang,
        )
        assert rc == 0, (
            f"--scope backend muss das Browser-Gate umgehen, bekam Exit {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )
        assert out_path.exists(), "e2e_verified.json wurde nicht geschrieben"
        data = json.loads(out_path.read_text())
        assert data["verified_commit"] == _repo_head_sha(repo)
        assert data["staging_verdict"].startswith("VERIFIED")


class TestDetectCommittedScope:
    """_detect_committed_scope() — wird intern von --check ohne --scope verwendet."""

    def test_scope_detection_returns_valid_string(self):
        """detect_scope muss einen der erwarteten Scope-Strings zurückgeben."""
        rc, out, err = _run_gate(["--detect-scope"])
        assert rc == 0, f"--detect-scope schlug fehl: {err}"
        scope = (out + err).strip().lower()
        valid_scopes = {"frontend-only", "backend", "full-stack", "docs-only"}
        assert any(s in scope for s in valid_scopes), (
            f"Unbekannter Scope-Wert: {scope!r}"
        )


class TestE2EVerifiedPersistence:
    """Regression-Tests: .claude/e2e_verified.json muss gitignored + untracked bleiben.

    Hintergrund: In e0c72c8 wurde die Datei aus dem Git-Index entfernt (Issue #525).
    Diese Tests stellen sicher, dass das Gate-Artefakt nie wieder versehentlich
    committed wird und dass git reset --hard es nicht loescht.
    """

    def test_e2e_verified_is_not_git_tracked(self):
        """AC-2: git ls-files --error-unmatch schlaegt fehl → Datei ist untracked."""
        result = subprocess.run(
            ["git", "ls-files", "--error-unmatch", ".claude/e2e_verified.json"],
            cwd=str(REPO_DIR),
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0, (
            ".claude/e2e_verified.json ist im Git-Index — muss untracked bleiben "
            "(Sofortfix e0c72c8 wurde rueckgaengig gemacht?). "
            f"Ausgabe: {result.stderr}"
        )

    def test_e2e_verified_survives_git_reset_hard(self, tmp_path):
        """AC-1: git reset --hard loescht untracked+gitignored Dateien nicht."""
        repo = tmp_path / "repo"
        repo.mkdir()
        subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(
            ["git", "config", "user.email", "test@test.com"],
            cwd=str(repo), check=True, capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test"],
            cwd=str(repo), check=True, capture_output=True,
        )
        gitignore = repo / ".gitignore"
        gitignore.write_text(".claude/e2e_verified.json\n")
        subprocess.run(["git", "add", ".gitignore"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "init"],
            cwd=str(repo), check=True, capture_output=True,
        )
        claude_dir = repo / ".claude"
        claude_dir.mkdir()
        verified = claude_dir / "e2e_verified.json"
        verified.write_text('{"verified_commit": "abc123", "staging_verdict": "VERIFIED"}')
        subprocess.run(
            ["git", "reset", "--hard", "HEAD"],
            cwd=str(repo), check=True, capture_output=True,
        )
        assert verified.exists(), (
            ".claude/e2e_verified.json wurde durch git reset --hard geloescht — "
            "sie muss als untracked Datei erhalten bleiben."
        )
        content = verified.read_text()
        assert "abc123" in content, (
            f"Dateiinhalt wurde veraendert — erwartet 'abc123', bekam: {content!r}"
        )


def _setup_repo_with_target(tmp_path, target_change="code"):
    """Repo mit HEAD auf altem Commit (C1) und einem separaten Ziel-Commit EXP (C2).

    Simuliert den Preflight-Zustand von deploy-gregor-prod.sh: der Arbeits-Checkout
    steht noch auf dem alten Prod-Commit (HEAD=C1), waehrend origin/main bereits auf
    EXP=C2 zeigt und noch NICHT ausgecheckt/resettet wurde.

    target_change: 'code' → EXP aendert src/-Datei (backend-Scope);
                   'docs'  → EXP aendert docs/-Datei (docs-only-Scope).
    Rueckgabe: (repo, c1, exp)
    """
    repo = _setup_repo(tmp_path)  # baseline C1, HEAD=C1
    c1 = _repo_head_sha(repo)
    if target_change == "docs":
        (repo / "docs").mkdir(exist_ok=True)
        (repo / "docs" / "note.md").write_text("# doc change\n")
    else:
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "mod.py").write_text("x = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "target change (EXP)")
    exp = _repo_head_sha(repo)
    # HEAD zurueck auf C1 — Prod-Checkout noch nicht auf origin/main resettet.
    # C2 bleibt als erreichbares Commit-Objekt per SHA referenzierbar.
    _git(repo, "reset", "--hard", c1)
    return repo, c1, exp


class TestGateCheckExpectedCommit:
    """Issue #1130: --expected-commit <sha> prueft gegen einen uebergebenen
    Ziel-Commit statt gegen HEAD — Voraussetzung fuer den Deploy-Preflight
    VOR git reset --hard / systemctl stop (henemm-infra#107).
    """

    def test_ac1_passes_when_target_attested_though_head_is_old(self, tmp_path):
        """AC-1: verified_commit == EXP, VERIFIED, frisch, HEAD != EXP → Exit 0."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "code")
        assert _repo_head_sha(repo) == c1, "Setup: HEAD muss auf altem C1 stehen"
        json_file = _write_e2e_json_in(repo, tmp_path, verified_commit=exp)
        rc, out, err = _run_gate_in(
            repo,
            ["--check", f"--expected-commit={exp}", f"--e2e-path={json_file}", "--scope=backend"],
        )
        assert rc == 0, (
            f"Erwartet Exit 0 (Ziel-Commit attestiert), bekam {rc}.\n"
            f"HEAD={c1[:8]} EXP={exp[:8]}\nstdout: {out}\nstderr: {err}"
        )

    def test_ac2_blocks_when_attestation_is_for_head_not_target(self, tmp_path):
        """AC-2: verified_commit == alter HEAD (!= EXP) → Exit 1, Meldung nennt EXP."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "code")
        json_file = _write_e2e_json_in(repo, tmp_path, verified_commit=c1)
        rc, out, err = _run_gate_in(
            repo,
            ["--check", f"--expected-commit={exp}", f"--e2e-path={json_file}", "--scope=backend"],
        )
        assert rc == 1, f"Erwartet Exit 1 (Ziel-Commit nicht attestiert), bekam {rc}"
        combined = (out + err).lower()
        assert exp[:8] in (out + err) or any(w in combined for w in ["expected", "ziel", "target"]), (
            f"Meldung soll den Ziel-Commit {exp[:8]} nennen, bekam: {out + err}"
        )

    def test_ac3_docs_only_target_skips_without_attestation(self, tmp_path):
        """AC-3: Diff HEAD..EXP nur docs → Exit 0 ohne e2e_verified.json."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "docs")
        nonexistent = str(tmp_path / "does_not_exist.json")
        rc, out, err = _run_gate_in(
            repo,
            ["--check", f"--expected-commit={exp}", f"--e2e-path={nonexistent}"],
        )
        assert rc == 0, (
            f"Erwartet Exit 0 (docs-only Ziel-Commit), bekam {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )

    def test_ac4_no_flag_uses_head_and_writes_marker(self, tmp_path):
        """AC-4: ohne --expected-commit exakt altes Verhalten (HEAD, Marker geschrieben)."""
        repo = _setup_repo(tmp_path)
        json_file = _write_e2e_json_in(repo, tmp_path)  # verified_commit == HEAD
        rc, out, err = _run_gate_in(
            repo, ["--check", f"--e2e-path={json_file}", "--scope=backend"]
        )
        assert rc == 0, f"Erwartet Exit 0 (Bestandsverhalten), bekam {rc}\n{out}\n{err}"
        marker = json.loads((repo / ".claude" / "last_gate_scope.json").read_text())
        assert marker.get("gate_scope_sha") == _repo_head_sha(repo), (
            "Ohne Flag muss der Scope-Marker weiterhin mit HEAD geschrieben werden."
        )

    def test_ac5_preflight_does_not_poison_head_marker(self, tmp_path):
        """AC-5: --expected-commit-Lauf mit HEAD != EXP schreibt keinen HEAD-Marker."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "code")
        json_file = _write_e2e_json_in(repo, tmp_path, verified_commit=exp)
        rc, out, err = _run_gate_in(
            repo,
            ["--check", f"--expected-commit={exp}", f"--e2e-path={json_file}", "--scope=backend"],
        )
        assert rc == 0, f"Setup erwartet Exit 0, bekam {rc}\n{out}\n{err}"
        marker_path = repo / ".claude" / "last_gate_scope.json"
        if marker_path.exists():
            marker = json.loads(marker_path.read_text())
            assert marker.get("gate_scope_sha") != c1, (
                "Preflight darf den noch-nicht-ausgerollten HEAD nicht als "
                "Scope-Marker cachen (Cache-Poisoning)."
            )

    def test_f001_unresolvable_expected_commit_fails_closed(self, tmp_path):
        """F001 (Adversary): ein nicht auflösbarer EXP (Tippfehler / nicht gefetcht)
        darf NIE fail-open. `git diff HEAD <EXP>` scheitert → frueher faelschlich
        'docs-only' → Exit 0 OHNE Attestations-Pruefung. Muss fail-closed Exit 1 sein."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "code")
        nonexistent = str(tmp_path / "nope.json")
        bogus = "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"
        rc, out, err = _run_gate_in(
            repo, ["--check", f"--expected-commit={bogus}", f"--e2e-path={nonexistent}"]
        )
        assert rc == 1, (
            f"Unaufloesbarer EXP muss fail-closed (Exit 1) sein, bekam {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )

    def test_f001_empty_expected_commit_fails_closed(self, tmp_path):
        """F001 (Adversary): leerer --expected-commit (leere Shell-Variable im
        Deploy-Script) → fail-closed Exit 1, nicht stiller docs-only-Skip."""
        repo, c1, exp = _setup_repo_with_target(tmp_path, "code")
        nonexistent = str(tmp_path / "nope.json")
        rc, out, err = _run_gate_in(
            repo, ["--check", "--expected-commit=", f"--e2e-path={nonexistent}"]
        )
        assert rc == 1, (
            f"Leerer EXP muss fail-closed (Exit 1) sein, bekam {rc}.\n"
            f"stdout: {out}\nstderr: {err}"
        )


class TestFix4WriteVerdictRejectsPlaceholder:
    """RED (#1327/#1228 Fix 4, AC-5): --write-verdict akzeptiert nur Strings,
    die mit VERIFIED/AMBIGUOUS/BROKEN beginnen. Ein Platzhalter wie 'TEST'
    (beginnt mit keinem der drei Praefixe) muss abgelehnt werden — Exit != 0,
    und eine bereits bestehende Attestation fuer denselben Commit bleibt
    byteidentisch unveraendert (kein Schreibversuch)."""

    def test_placeholder_verdict_returns_nonzero_and_leaves_attestation_untouched(
        self, tmp_path
    ):
        out_path = tmp_path / "e2e_verified.json"
        out_path.write_text(
            json.dumps(
                {
                    "verified_commit": _head_sha(),
                    "staging_verdict": "VERIFIED: Bestand gruen",
                    "langs": ["de", "en"],
                    "findings": [],
                    "verified_at": datetime.now(timezone.utc).isoformat(),
                    "environment": "staging",
                    "scope": "backend",
                },
                indent=2,
            )
        )
        before = out_path.read_text()

        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))

        rc, out, err = _run_gate(
            [
                "--write-verdict",
                "TEST: irgendwas", "--langs", "de,en",
                "--findings-json",
                str(findings),
                "--e2e-path",
                str(out_path),
            ]
        )

        assert rc != 0, (
            f"Platzhalter-Verdict 'TEST: irgendwas' muss Exit != 0 liefern, "
            f"bekam {rc}.\nstdout: {out}\nstderr: {err}"
        )
        after = out_path.read_text()
        assert after == before, (
            "Bestehende Attestation wurde trotz abgelehntem Platzhalter-Verdict "
            f"veraendert.\nvorher: {before}\nnachher: {after}"
        )


class TestFix4VerdictWhitelistCaseSensitiveAndTrimmed:
    """Regressions-Schutz fuer Adversary-Fund F001 (#1327/#1228, AC-5, HIGH):
    die Positiv-Whitelist prueft case-sensitiv auf dem GETRIMMTEN
    Verdict-String, und genau dieser getrimmte String landet in
    staging_verdict — Schreib- ('--write-verdict') und Lese-Pfad
    ('--check'/gate_check) teilen dieselbe Bedingung. Vor dem Fix passierte
    z.B. 'verified: klein' (Kleinschreibung) die Schreib-Whitelist (die
    damals case-insensitiv auf verdict_upper prüfte), wurde geschrieben, und
    scheiterte danach am case-sensitiven Lese-Check in gate_check — eine
    Attestation, die niemals ein Deploy-Gate bestehen konnte."""

    def _write_baseline(self, out_path: Path) -> str:
        out_path.write_text(
            json.dumps(
                {
                    "verified_commit": _head_sha(),
                    "staging_verdict": "VERIFIED: Bestand gruen",
                    "langs": ["de", "en"],
                    "findings": [],
                    "verified_at": datetime.now(timezone.utc).isoformat(),
                    "environment": "staging",
                    "scope": "backend",
                },
                indent=2,
            )
        )
        return out_path.read_text()

    def test_lowercase_verified_prefix_rejected_and_file_untouched(self, tmp_path):
        out_path = tmp_path / "e2e_verified.json"
        before = self._write_baseline(out_path)
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))

        rc, out, err = _run_gate(
            [
                "--write-verdict", "verified: klein", "--langs", "de,en",
                "--findings-json", str(findings),
                "--e2e-path", str(out_path),
            ]
        )

        assert rc != 0, (
            f"'verified: klein' (Kleinschreibung) muss Exit != 0 liefern, "
            f"bekam {rc}.\nstdout: {out}\nstderr: {err}"
        )
        assert out_path.read_text() == before, (
            "Bestehende Attestation wurde trotz abgelehntem "
            "Kleinschreibungs-Verdict veraendert."
        )

    def test_lowercase_verified_prefix_with_padding_rejected_and_file_untouched(
        self, tmp_path
    ):
        out_path = tmp_path / "e2e_verified.json"
        before = self._write_baseline(out_path)
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))

        rc, out, err = _run_gate(
            [
                "--write-verdict", "  verified: mit rand  ", "--langs", "de,en",
                "--findings-json", str(findings),
                "--e2e-path", str(out_path),
            ]
        )

        assert rc != 0, (
            f"'  verified: mit rand  ' (Kleinschreibung + Rand-Whitespace) "
            f"muss Exit != 0 liefern, bekam {rc}.\nstdout: {out}\nstderr: {err}"
        )
        assert out_path.read_text() == before, (
            "Bestehende Attestation wurde trotz abgelehntem Verdict veraendert."
        )

    def test_padded_correct_case_verified_is_accepted_and_passes_check_roundtrip(
        self, tmp_path
    ):
        """Schreib-/Lese-Rundlauf: ' VERIFIED: mit rand ' (nur Rand-Whitespace,
        korrekte Gross-/Kleinschreibung) wird getrimmt akzeptiert UND ein
        anschliessender --check-Lauf gegen genau diese Datei akzeptiert sie
        ebenfalls (F001-Kern: Schreib- und Lese-Pfad duerfen nie auseinander-
        laufen)."""
        out_path = tmp_path / "e2e_verified.json"
        findings = tmp_path / "findings.json"
        findings.write_text(json.dumps([]))

        rc_write, out_w, err_w = _run_gate(
            [
                "--write-verdict", " VERIFIED: mit rand ", "--langs", "de,en", "--scope", "backend",
                "--findings-json", str(findings),
                "--e2e-path", str(out_path),
            ]
        )
        assert rc_write == 0, (
            f"' VERIFIED: mit rand ' (korrekte Gross-/Kleinschreibung, nur "
            f"Rand-Whitespace) muss Exit 0 liefern, bekam {rc_write}.\n"
            f"stdout: {out_w}\nstderr: {err_w}"
        )
        assert out_path.exists(), "e2e_verified.json wurde nicht geschrieben"
        data = json.loads(out_path.read_text())
        assert data["staging_verdict"] == "VERIFIED: mit rand", (
            f"staging_verdict muss der getrimmte String sein, bekam: "
            f"{data['staging_verdict']!r}"
        )

        rc_check, out_c, err_c = _run_gate(
            ["--check", "--e2e-path", str(out_path), "--scope=backend"]
        )
        assert rc_check == 0, (
            f"Rundlauf: --check gegen dieselbe Datei muss den getrimmten "
            f"VERIFIED-Verdict akzeptieren, bekam Exit {rc_check}.\n"
            f"stdout: {out_c}\nstderr: {err_c}"
        )
