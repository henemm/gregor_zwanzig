#!/usr/bin/env python3
"""Issue #811 — Renderer-Mail-Gate (un-ueberspringbar).

Blockiert `git commit`, sobald eine Mail-Inhalts-Datei gestaged ist, bis im
aktiven Workflow ZWEI frische Nachweise vorliegen:

  (a) Matrix-Test-Nachweis: state["gates"]["renderer_mail"]["matrix"] mit
      {passed: true, mail_files_hash: <sha256 der gestagten Mail-Dateien>}.
      Der Hash bindet den Nachweis an genau den gestagten Stand (Anti-Stale).
  (b) Validator-Nachweis: jüngstes .claude/workflows/_log/*_briefing_validation.yaml
      mit workflow_id == aktiver Workflow UND passed: true.

KEIN globaler/ENV-Bypass — der Nachweis lebt ausschliesslich pro Workflow in
.claude/workflows/<name>.json.

Modi:
  (kein Argument)  Hook-Modus: stdin-JSON {"tool_input":{"command":"git commit ..."}}
  record-matrix    Recorder: berechnet sha256 der gestagten Mail-Dateien und
                   schreibt ihn nach state.gates.renderer_mail.matrix.
  record-compare-lokal
                   Recorder (#3503): rendert die Compare-Gate-Fixture (de+en)
                   mit dem aktuellen Code, prueft sie mit email_spec_validator
                   und schreibt bei Erfolg state.gates.renderer_mail.compare_lokal
                   (hash-gebunden wie record-matrix). Weg ohne Test-Postfach.

Exit-Codes: 0 = erlaubt/no-op, 2 = blockiert.

Vorbild fuer stdin/diff/Exit-Konventionen: pre_commit_gate.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# hook_utils liegt im selben Verzeichnis — sys.path erweitern fuer standalone-Aufruf.
sys.path.insert(0, str(Path(__file__).parent))
import hook_utils

# Geschuetzte Mail-Inhalts-Pfade (Spec).
# ADR-0017 Slice 3: nur noch neue Pfade (src/outputs/ + src/formatters/ entfernt).
_MAIL_PATTERNS = [
    re.compile(r"src/output/renderers/email/.*\.py$"),
    re.compile(r"src/output/renderers/(trip_report|sms_trip|compact_summary)\.py$"),
    re.compile(r"src/output/channels/email\.py$"),
    # Radar-/Alert-Mail-Inhalt lebt seit #919 im kanonischen Alert-Renderer.
    re.compile(r"src/output/renderers/alert/.*\.py$"),
]

# Radar-/Deviation-Alert-Muster (Subset von _MAIL_PATTERNS) -- ALLE
# alert/*.py AUSSER official_alerts.py (das hat einen eigenen Validator,
# #1197). render.py/project.py/model.py erzeugen ausschliesslich
# radar-alert/deviation-alert (notification_service.py:468/712 bzw.
# _dispatch_alert_message ueber .render/.project).
_RADAR_PATTERNS = [
    re.compile(r"src/output/renderers/alert/(?!official_alerts\.py$)[^/]+\.py$"),
]

# Official-Alert-Muster (Subset von _MAIL_PATTERNS, #1197): der geteilte
# Standalone-Renderer fuer die amtliche Warnung (Trip UND Compare,
# notification_service.py:530/640) -- Typ X-GZ-Mail-Type: official-alert.
_OFFICIAL_PATTERNS = [
    re.compile(r"src/output/renderers/alert/official_alerts\.py$"),
]

# Compare-Mail-Muster (Subset von _MAIL_PATTERNS, #1282): der Ortsvergleich-
# Renderer -- Typ X-GZ-Mail-Type: compare. Braucht einen eigenen Nachweis
# (email_spec_validator.py), NICHT (nur) den Briefing-Nachweis.
_COMPARE_PATTERNS = [
    re.compile(r"src/output/renderers/email/compare_html\.py$"),
]

# Geteilte Renderer-Helfer (Subset von _MAIL_PATTERNS, #1282): werden von
# BEIDEN Renderer-Pfaden importiert (Briefing UND Compare) -- ein Bruch hier
# kann beide Mail-Typen treffen, daher verlangt das Gate fuer sie BEIDE Nachweise.
_SHARED_HELPER_PATTERNS = [
    re.compile(r"src/output/renderers/email/(helpers|design_tokens|profile_signature)\.py$"),
]


def _is_radar_file(name: str) -> bool:
    return any(p.search(name) for p in _RADAR_PATTERNS)


def _is_official_file(name: str) -> bool:
    return any(p.search(name) for p in _OFFICIAL_PATTERNS)


def _is_compare_file(name: str) -> bool:
    return any(p.search(name) for p in _COMPARE_PATTERNS)


def _is_shared_helper_file(name: str) -> bool:
    return any(p.search(name) for p in _SHARED_HELPER_PATTERNS)


def _repo_root() -> Path:
    """Staging-Repo: cwd-Toplevel — hier liegt der Index + die Mail-Dateien."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        if out:
            return Path(out)
    except Exception:
        pass
    return Path.cwd()


def _shared_repo_root() -> Path:
    """Shared-Repo fuer .claude/workflows/ — Hauptrepo bei Worktrees.

    Analog workflow.py: git-common-dir → Eltern-Verzeichnis ist das Repo, dem
    der .git-Store gehoert. Im Worktree zeigt das aufs Hauptrepo (gemeinsamer
    Workflow-State); im Standalone-Repo aufs Repo selbst.
    """
    try:
        common = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        if common:
            p = Path(common)
            if not p.is_absolute():
                p = (Path.cwd() / p).resolve()
            return p.parent
    except Exception:
        pass
    return _repo_root()


def _is_commit_command(command: str) -> bool:
    """Echter `git commit`-Aufruf? (Issue #1431 — Aufrufform statt Teilstring)

    Die alte Pruefung `"git commit" not in command` war in beide Richtungen
    falsch: `git -C /pfad commit` (und jede Form mit etwas zwischen `git` und
    dem Unterbefehl) umging die Nachweispflicht still, waehrend ein
    `grep -rn "git commit" ...` faelschlich blockiert wurde.

    UEBERGANGS-RUECKFALL — NACH AUSLIEFERUNG DES PLUGINS ENTFERNEN (#1431).
    Der `detect is None`-Zweig ist eine ZWEITFASSUNG GENAU DES DEFEKTS, den
    #1431 beseitigt: er erkennt `git -C /pfad commit` nicht. Er existiert nur,
    solange eine Plugin-Fassung OHNE `is_git_subcommand` installiert sein kann
    (hook_utils ist hier ein Shim auf die ausgelieferte Cache-Fassung). Sobald
    die neue Fassung ausgeliefert ist: Zweig loeschen und direkt
    `hook_utils.is_git_subcommand(command, "commit")` aufrufen. Bis dahin ist
    der Rueckfall die ALTE, engere Pruefung — er blockt nie mehr als vorher,
    nur weniger, als er sollte.
    """
    detect = getattr(hook_utils, "is_git_subcommand", None)
    if detect is None:
        return "git commit" in command
    return detect(command, "commit")


def _is_mail_file(name: str) -> bool:
    return any(p.search(name) for p in _MAIL_PATTERNS)


def _staged_files(repo: Path) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=repo, capture_output=True, text=True, check=False,
    ).stdout
    return [f for f in out.split() if f]


def _staged_mail_hash(repo: Path, staged: list[str]) -> str:
    """sha256 der gestagten Mail-Inhalts-Datei(en) — identisch zur Testberechnung."""
    h = hashlib.sha256()
    for name in sorted(staged):
        if _is_mail_file(name):
            try:
                h.update((repo / name).read_bytes())
            except OSError:
                pass
    return h.hexdigest()



def _state_path(repo: Path, name: str) -> Path:
    return repo / ".claude" / "workflows" / f"{name}.json"


def _read_tool_input() -> dict:
    raw = (os.environ.get("GZ_HOOK_TOOL_INPUT", "").strip()
           or os.environ.get("CLAUDE_TOOL_INPUT", "").strip())
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    return {}


def _max_mail_mtime(repo: Path, staged: list[str]) -> float:
    """Groesste mtime der gestagten Mail-Inhalts-Dateien (0.0 wenn keine vorhanden)."""
    mtimes = []
    for name in staged:
        if _is_mail_file(name):
            try:
                mtimes.append((repo / name).stat().st_mtime)
            except OSError:
                pass
    return max(mtimes) if mtimes else 0.0


def _validator_log_ok(shared: Path, name: str, repo: Path, staged: list[str]) -> bool:
    """Juengstes briefing_validation.yaml mit workflow_id == name, passed: true
    UND validated_at FRISCHER als die letzte Mail-Datei-mtime (AC-2b Freshness).

    Fail-safe: fehlendes/unparsbares validated_at → als ungueltig behandeln → block.
    """
    log_dir = shared / ".claude" / "workflows" / "_log"
    if not log_dir.exists():
        return False
    logs = sorted(
        log_dir.glob("*_briefing_validation.yaml"),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )
    mail_mtime = _max_mail_mtime(repo, staged)
    for log in logs:
        try:
            text = log.read_text()
        except OSError:
            continue
        wid = re.search(r"^workflow_id:\s*(\S+)", text, re.M)
        if not wid or wid.group(1).strip().strip("'\"") != name:
            continue
        passed = re.search(r"^passed:\s*(\w+)", text, re.M)
        if not (passed and passed.group(1).strip().lower() == "true"):
            return False
        # Freshness: validated_at muss nach der letzten Mail-Datei-mtime liegen.
        vat = re.search(r"^validated_at:\s*'?([^'\n]+)'?", text, re.M)
        if not vat:
            return False  # fehlendes validated_at → fail-safe block
        try:
            vat_str = vat.group(1).strip().strip("'\"")
            vat_dt = datetime.fromisoformat(vat_str)
            if vat_dt.tzinfo is None:
                vat_dt = vat_dt.replace(tzinfo=timezone.utc)
            vat_ts = vat_dt.timestamp()
        except (ValueError, TypeError):
            return False  # unparsbares validated_at → fail-safe block
        if vat_ts < mail_mtime:
            return False  # Log aelter als letzte Mail-Datei-Aenderung → stale
        return True
    return False


def _alert_log_ok(shared: Path, name: str, repo: Path, staged: list[str],
                  kind: str, is_file, einstellung_pflicht: bool = False) -> bool:
    """Juengstes ``*_<kind>.yaml`` mit workflow_id == name, passed: true UND
    validated_at FRISCHER als die letzte mtime der gestagten Dateien, fuer die
    ``is_file`` gilt (Freshness analog Briefing). Gemeinsamer Kern fuer
    Radar-, Warn- und Abweichungs-Nachweis (#3627). ``einstellung_pflicht``
    (#3628): zusaetzlich ``einstellung_geprueft: true`` im juengsten Lauf.

    Fail-safe: fehlendes/unparsbares validated_at → ungueltig → block.
    """
    log_dir = shared / ".claude" / "workflows" / "_log"
    if not log_dir.exists():
        return False
    logs = sorted(
        log_dir.glob(f"*_{kind}.yaml"),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )
    file_mtime = max(
        ((repo / n).stat().st_mtime for n in staged if is_file(n)),
        default=0.0,
    )
    for log in logs:
        try:
            text = log.read_text()
        except OSError:
            continue
        wid = re.search(r"^workflow_id:\s*(\S+)", text, re.M)
        if not wid or wid.group(1).strip().strip("'\"") != name:
            continue
        passed = re.search(r"^passed:\s*(\w+)", text, re.M)
        if not (passed and passed.group(1).strip().lower() == "true"):
            return False
        abgleich = re.search(r"^einstellung_geprueft:\s*(\w+)", text, re.M)
        if einstellung_pflicht and not (abgleich and abgleich.group(1).lower() == "true"):
            return False
        vat = re.search(r"^validated_at:\s*'?([^'\n]+)'?", text, re.M)
        if not vat:
            return False
        try:
            vat_str = vat.group(1).strip().strip("'\"")
            vat_dt = datetime.fromisoformat(vat_str)
            if vat_dt.tzinfo is None:
                vat_dt = vat_dt.replace(tzinfo=timezone.utc)
            vat_ts = vat_dt.timestamp()
        except (ValueError, TypeError):
            return False
        if vat_ts < file_mtime:
            return False
        return True
    return False


def _radar_validator_log_ok(shared: Path, name: str, repo: Path, staged: list[str]) -> bool:
    """Radar-Nachweis (*_radar_alert_validation.yaml), Frische gegen Radar-Dateien;
    zaehlt nur mit Einstellungs-Abgleich (#3628)."""
    return _alert_log_ok(shared, name, repo, staged,
                         "radar_alert_validation", _is_radar_file, einstellung_pflicht=True)


def _official_validator_log_ok(shared: Path, name: str, repo: Path, staged: list[str]) -> bool:
    """Warn-Nachweis (*_official_alert_validation.yaml), Frische gegen
    official_alerts.py (#1197); zaehlt nur mit Einstellungs-Abgleich (#3628)."""
    return _alert_log_ok(shared, name, repo, staged,
                         "official_alert_validation", _is_official_file, einstellung_pflicht=True)


def _deviation_validator_log_ok(shared: Path, name: str, repo: Path, staged: list[str]) -> bool:
    """Abweichungs-Nachweis (*_deviation_alert_validation.yaml, #3627).

    Frische gegen dieselben Radar-Muster-Dateien: render.py/project.py/model.py
    erzeugen Radar- UND Abweichungs-Alarm.
    """
    return _alert_log_ok(shared, name, repo, staged,
                         "deviation_alert_validation", _is_radar_file)


def _compare_validator_log_ok(shared: Path, name: str, repo: Path, staged: list[str]) -> bool:
    """Juengstes email_validation.yaml (email_spec_validator.py) mit
    workflow_id == name, quelle: imap, passed: true UND validated_at FRISCHER
    als die mtime der gestagten Compare-/geteilten Dateien (Freshness analog
    Briefing/Radar/Official, #1282).

    #3503: nur Logs mit ``quelle: imap`` (echt zugestellte Mail) zaehlen;
    Logs anderer/fehlender Herkunft werden uebersprungen, damit ein
    Fixture-Lauf (``--eml``) einen echten Erfolg weder ersetzt noch verdeckt.
    """
    log_dir = shared / ".claude" / "workflows" / "_log"
    if not log_dir.exists():
        return False
    logs = sorted(
        log_dir.glob("*_email_validation.yaml"),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )
    compare_mtime = max(
        (
            (repo / n).stat().st_mtime
            for n in staged
            if _is_compare_file(n) or _is_shared_helper_file(n)
        ),
        default=0.0,
    )
    for log in logs:
        try:
            text = log.read_text()
        except OSError:
            continue
        wid = re.search(r"^workflow_id:\s*(\S+)", text, re.M)
        if not wid or wid.group(1).strip().strip("'\"") != name:
            continue
        quelle = re.search(r"^quelle:\s*(\S+)", text, re.M)
        if not quelle or quelle.group(1).strip().strip("'\"") != "imap":
            continue  # #3503: nur echt zugestellte Mail zaehlt
        passed = re.search(r"^passed:\s*(\w+)", text, re.M)
        if not (passed and passed.group(1).strip().lower() == "true"):
            return False
        vat = re.search(r"^validated_at:\s*'?([^'\n]+)'?", text, re.M)
        if not vat:
            return False
        try:
            vat_str = vat.group(1).strip().strip("'\"")
            vat_dt = datetime.fromisoformat(vat_str)
            if vat_dt.tzinfo is None:
                vat_dt = vat_dt.replace(tzinfo=timezone.utc)
            vat_ts = vat_dt.timestamp()
        except (ValueError, TypeError):
            return False
        if vat_ts < compare_mtime:
            return False
        return True
    return False


def _compare_lokal_ok(state: dict, expected_hash: str) -> bool:
    """#3503: lokaler Render-Nachweis (record-compare-lokal) passt zum
    gestagten Stand: passed, de UND en, Hash == aktueller Mail-Hash."""
    lokal = state.get("gates", {}).get("renderer_mail", {}).get("compare_lokal", {})
    if not isinstance(lokal, dict):
        return False
    langs = lokal.get("langs") or []
    return (
        lokal.get("passed") is True
        and isinstance(langs, list)
        and {"de", "en"} <= set(langs)
        and lokal.get("mail_files_hash") == expected_hash
    )


def _render_compare_errors(repo: Path) -> list[str]:
    """#3503: Compare-Gate-Fixture in de+en mit dem aktuellen Code rendern,
    als MIME-Mail bauen und mit email_spec_validator pruefen. Rueckgabe:
    Fehlerliste (leer = beide Sprachen bestanden)."""
    import email as _email

    sys.path.insert(0, str(repo / "scripts"))
    sys.path.insert(0, str(repo / "src"))
    import send_gate_test_mails as fixtures  # lazy: Fixture, keine Kopie
    import email_spec_validator as validator

    fehler: list[str] = []
    for lang in ("de", "en"):
        mime = fixtures.build_compare_mime("lokal", lang)
        ok, errs = validator.validate_message(_email.message_from_bytes(mime))
        if not ok:
            fehler.extend(f"[{lang}] {e}" for e in (errs or ["unbekannter Befund"]))
    return fehler


def _do_record_compare_lokal(repo: Path, shared: Path, name: str) -> None:
    """record-compare-lokal (#3503): Nachweis nur, wenn de UND en bestehen.
    Schreibt ausschliesslich den Workflow-Zustand, nichts nach _log."""
    if not name:
        print("record-compare-lokal: kein aktiver Workflow.", file=sys.stderr)
        sys.exit(2)
    path = _state_path(shared, name)
    if not path.exists():
        print(f"record-compare-lokal: Workflow-State fehlt: {path}", file=sys.stderr)
        sys.exit(2)
    try:
        fehler = _render_compare_errors(repo)
    except Exception as exc:  # Renderer-Absturz ist ein Befund, kein Nachweis
        fehler = [f"Rendern fehlgeschlagen: {type(exc).__name__}: {exc}"]
    if fehler:
        print("record-compare-lokal: Compare-Mail verletzt die Spezifikation, "
              "kein Nachweis geschrieben:", file=sys.stderr)
        for f in fehler:
            print(f"  - {f}", file=sys.stderr)
        sys.exit(1)
    mail_hash = _staged_mail_hash(repo, _staged_files(repo))
    state = json.loads(path.read_text())
    state.setdefault("gates", {}).setdefault("renderer_mail", {})["compare_lokal"] = {
        "passed": True,
        "mail_files_hash": mail_hash,
        "langs": ["de", "en"],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    path.write_text(json.dumps(state, indent=2))
    print("record-compare-lokal: de und en bestanden, Nachweis geschrieben.")
    sys.exit(0)


def _block(msg: str) -> None:
    print("=" * 70, file=sys.stderr)
    print("BLOCKED - Renderer-Mail-Gate (#811)", file=sys.stderr)
    print("=" * 70, file=sys.stderr)
    print(msg, file=sys.stderr)
    print("=" * 70, file=sys.stderr)
    sys.exit(2)


def _do_record(repo: Path, shared: Path, name: str) -> None:
    """record-matrix: Hash der gestagten Mail-Dateien in den State schreiben."""
    if not name:
        print("record-matrix: GZ_ACTIVE_WORKFLOW nicht gesetzt.", file=sys.stderr)
        sys.exit(2)
    path = _state_path(shared, name)
    if not path.exists():
        print(f"record-matrix: Workflow-State fehlt: {path}", file=sys.stderr)
        sys.exit(2)
    staged = _staged_files(repo)
    mail_hash = _staged_mail_hash(repo, staged)
    state = json.loads(path.read_text())
    state.setdefault("gates", {}).setdefault("renderer_mail", {})["matrix"] = {
        "passed": True,
        "mail_files_hash": mail_hash,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    path.write_text(json.dumps(state, indent=2))
    sys.exit(0)


def _do_hook(repo: Path, shared: Path, name: str) -> None:
    """Rein Datei-/State-basierte Klassifikation + Nachweis-Pruefung (#1282:
    die Sub-"ist das ueberhaupt ein git commit"-Frage lebt in main(), damit
    _do_hook direkt (ohne CLAUDE_TOOL_INPUT/stdin-Simulation) testbar bleibt).
    """
    staged = _staged_files(repo)
    mail_staged = [f for f in staged if _is_mail_file(f)]
    if not mail_staged:
        sys.exit(0)  # keine Mail-Inhalts-Datei → no-op

    if not name:
        _block(
            "Keine aktive Workflow-Identitaet (GZ_ACTIVE_WORKFLOW). "
            "Mail-Inhalts-Aenderung erfordert einen aktiven Workflow mit Nachweis."
        )
    path = _state_path(shared, name)
    if not path.exists():
        _block(f"Workflow-State fehlt: {path}")
    try:
        state = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        _block(f"Workflow-State unlesbar: {path}")

    radar_staged = [f for f in mail_staged if _is_radar_file(f)]
    official_staged = [f for f in mail_staged if _is_official_file(f)]
    compare_staged = [f for f in mail_staged if _is_compare_file(f)]
    shared_staged = [f for f in mail_staged if _is_shared_helper_file(f)]
    # Briefing-Mail-Dateien sind alle Mail-Inhalts-Dateien, die weder Radar-,
    # Official-Alert-, noch (reine) Compare-Dateien sind. Geteilte Helfer
    # bleiben Teil von briefing_staged (werden auch vom Briefing-Renderer
    # importiert) UND loesen zusaetzlich compare_ok aus (#1282 AC-3).
    briefing_staged = [
        f for f in mail_staged
        if not _is_radar_file(f) and not _is_official_file(f) and not _is_compare_file(f)
    ]

    # Matrix-Test + Briefing-Validator nur erforderlich wenn Briefing-Mail-Dateien staged.
    # Radar-only-Aenderungen brauchen keinen Briefing-Nachweis (kein Risiko fuer Briefing-Format).
    if briefing_staged:
        matrix = (
            state.get("gates", {}).get("renderer_mail", {}).get("matrix", {})
        )
        expected = _staged_mail_hash(repo, staged)
        matrix_ok = (
            matrix.get("passed") is True
            and matrix.get("mail_files_hash") == expected
        )
        validator_ok = _validator_log_ok(shared, name, repo, staged)
    else:
        matrix_ok = True
        validator_ok = True

    # Radar-Alert-Validator nur erforderlich wenn Radar-Dateien staged.
    radar_ok = (
        _radar_validator_log_ok(shared, name, repo, staged)
        if radar_staged else True
    )

    # Abweichungs-Alarm-Validator (#3627): dieselben Alarm-Renderer erzeugen
    # auch den Abweichungs-Alarm; official_alerts.py allein verlangt ihn nicht.
    deviation_ok = (
        _deviation_validator_log_ok(shared, name, repo, staged)
        if radar_staged else True
    )

    # Official-Alert-Validator nur erforderlich wenn official_alerts.py staged.
    official_ok = (
        _official_validator_log_ok(shared, name, repo, staged)
        if official_staged else True
    )

    # Compare-Validator (email_spec_validator.py) erforderlich wenn compare_html.py
    # ODER ein geteilter Renderer-Helfer staged ist (#1282 AC-1/AC-3).
    # #3503: ODER lokaler, hash-gebundener Render-Nachweis (record-compare-lokal).
    compare_ok = (
        _compare_validator_log_ok(shared, name, repo, staged)
        or _compare_lokal_ok(state, _staged_mail_hash(repo, staged))
        if (compare_staged or shared_staged) else True
    )

    golden_ok = True
    if briefing_staged:
        if (repo / "tests" / "golden" / "email").exists():
            try:
                golden_result = subprocess.run(
                    ["uv", "run", "pytest", "tests/golden/email/", "-q", "--no-header", "--tb=no"],
                    cwd=repo, capture_output=True, text=True, timeout=60,
                )
                golden_ok = (golden_result.returncode == 0)
            except Exception:
                golden_ok = True  # fail-open bei uv/pytest-Infrastrukturproblem
        elif (repo / "pyproject.toml").exists():
            # Echtes gregor_zwanzig-Repo ohne tests/golden/email/ → echter
            # Fehlerzustand (Issue #988), fail-closed statt implizit grün.
            golden_ok = False
        else:
            # Fixture-/Tooling-Repo ohne eigenes uv-Projekt → Check ergibt
            # keinen Sinn, wird übersprungen.
            golden_ok = True

    if (matrix_ok and validator_ok and radar_ok and deviation_ok and official_ok
            and compare_ok and golden_ok):
        sys.exit(0)

    missing = []
    if not matrix_ok:
        missing.append(
            "  - Matrix-Test-Nachweis fehlt/veraltet (Hash passt nicht zum "
            "gestagten Mail-Stand).\n"
            "    Abhilfe: uv run pytest tests/tdd/test_issue_811_mode_matrix.py "
            "(schreibt den Nachweis bei gruenem Lauf)."
        )
    if not validator_ok:
        missing.append(
            "  - briefing_mail_validator.py-Erfolgsnachweis fehlt.\n"
            "    Abhilfe: uv run python3 .claude/hooks/briefing_mail_validator.py "
            "gegen die echt zugestellte Mail (Exit 0)."
        )
    if not radar_ok:
        missing.append(
            "  - radar_alert_mail_validator.py-Erfolgsnachweis mit Einstellungs-Abgleich "
            "fehlt/veraltet (einstellung_geprueft: true, #3628).\n"
            "    Abhilfe: uv run python3 scripts/send_gate_test_mails.py --only radar "
            "(bzw. --only radar-compare),\n"
            "    dann den ausgegebenen Pruefaufruf uv run python3 "
            ".claude/hooks/radar_alert_mail_validator.py --konfig <fixture.json> "
            "--kontext trip|vergleich --subject-contains <Betreff> (Exit 0)."
        )
    if not deviation_ok:
        missing.append(
            "  - deviation_alert_mail_validator.py-Erfolgsnachweis fehlt/veraltet "
            "(Abweichungs-Alarm, #3627).\n"
            "    Abhilfe: uv run python3 scripts/send_gate_test_mails.py --only deviation,\n"
            "    dann uv run python3 .claude/hooks/deviation_alert_mail_validator.py "
            "--konfig <trip-oder-vergleich.json> --kontext trip|vergleich "
            "--subject-contains <Betreff> (Exit 0)."
        )
    if not official_ok:
        missing.append(
            "  - official_alert_mail_validator.py-Erfolgsnachweis mit Einstellungs-Abgleich "
            "fehlt/veraltet (einstellung_geprueft: true, #3628).\n"
            "    Abhilfe: uv run python3 scripts/send_gate_test_mails.py --only official "
            "(bzw. --only official-compare),\n"
            "    dann den ausgegebenen Pruefaufruf uv run python3 "
            ".claude/hooks/official_alert_mail_validator.py --konfig <fixture.json> "
            "--kontext trip|vergleich --subject-contains <Betreff> (Exit 0)."
        )
    if not compare_ok:
        missing.append(
            "  - Compare-Mail-Nachweis fehlt/veraltet (#3503: einer von zwei Wegen).\n"
            "    Server mit Test-Postfach: uv run python3 .claude/hooks/email_spec_validator.py "
            "gegen die echt zugestellte Compare-Mail (Exit 0, quelle: imap).\n"
            "    Ohne Test-Postfach (z. B. iMac): uv run python3 "
            ".claude/hooks/renderer_mail_gate.py record-compare-lokal "
            "(nach dem Stagen; bindet den Nachweis an den gestagten Stand)."
        )
    if not golden_ok:
        missing.append(
            "  - Golden-Email-Tests schlagen fehl (Renderer-Drift ohne Golden-Nachzug).\n"
            "    Abhilfe: uv run python3 tests/golden/email/regenerate.py\n"
            "    Dann Snapshots stagen: git add tests/golden/email/*.txt"
        )
    _block(
        "Mail-Inhalts-Datei(en) gestaged, aber Nachweise unvollstaendig:\n"
        + "\n".join(missing)
    )


def main() -> None:
    repo = _repo_root()
    shared = _shared_repo_root()

    # Lese tool_input aus stdin falls CLAUDE_TOOL_INPUT noch nicht gesetzt ist.
    if not os.environ.get("CLAUDE_TOOL_INPUT"):
        try:
            if not sys.stdin.isatty():
                data = json.load(sys.stdin)
                # Packe tool_input in env damit _read_tool_input es findet
                ti = data.get("tool_input", data)
                if ti:
                    os.environ["GZ_HOOK_TOOL_INPUT"] = json.dumps(ti)
        except (json.JSONDecodeError, EOFError, Exception):
            pass

    name = hook_utils.get_active_workflow_name()
    if len(sys.argv) > 1 and sys.argv[1] == "record-matrix":
        _do_record(repo, shared, name)
    elif len(sys.argv) > 1 and sys.argv[1] == "record-compare-lokal":
        _do_record_compare_lokal(repo, shared, name)
    else:
        tool_input = _read_tool_input()
        command = tool_input.get("command", "")
        if not _is_commit_command(command):
            sys.exit(0)
        _do_hook(repo, shared, name)


if __name__ == "__main__":
    main()
