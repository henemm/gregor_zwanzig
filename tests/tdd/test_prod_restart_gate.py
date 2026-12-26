"""TDD-Tests Issue #3998 — Prod-Neustart-Sperre (PreToolUse:Bash).

Der Hook `.claude/hooks/prod_restart_gate.py` laeuft als echter Subprozess mit
stdin-JSON wie in Claude Code. Kein Mock; es wird nie ein Dienstbefehl
ausgefuehrt, der Hook bekommt den Befehl nur als Text.

Spec: docs/specs/fast/gate_3998_prod_neustart_sperre.md
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = REPO_ROOT / ".claude" / "hooks" / "prod_restart_gate.py"
SETTINGS = REPO_ROOT / ".claude" / "settings.json"

VERBS = ["stop", "restart", "try-restart", "kill", "disable", "mask"]
SERVICES = ["gregor-api", "gregor-python", "gregor-frontend"]


def _run_raw(stdin: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=20,
        cwd=str(REPO_ROOT),
    )


def _run(command: str) -> subprocess.CompletedProcess:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return _run_raw(json.dumps(payload))


def _settings_befehl() -> str:
    settings = json.loads(SETTINGS.read_text())
    eintraege = [
        hook["command"]
        for block in settings["hooks"]["PreToolUse"]
        if block.get("matcher") == "Bash"
        for hook in block.get("hooks", [])
        if "prod_restart_gate.py" in hook.get("command", "")
    ]
    assert len(eintraege) == 1, eintraege
    return eintraege[0]


# AC-1
def test_ac1_sudo_restart_prod_blockt_mit_notausweg_hinweis():
    res = _run("sudo systemctl restart gregor-api")
    assert res.returncode == 2, res.stderr
    assert "PROD_NEUSTART=ja" in res.stderr


# AC-2
@pytest.mark.parametrize("suffix", ["", ".service"])
@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("verb", VERBS)
def test_ac2_jedes_verb_jeder_dienst_blockt(verb, service, suffix):
    res = _run(f"sudo systemctl {verb} {service}{suffix}")
    assert res.returncode == 2, (verb, service, suffix, res.stderr)


# AC-3
@pytest.mark.parametrize(
    "command",
    [
        "sudo systemctl restart gregor-api gregor-python",
        "sudo systemctl restart gregor-frontend-staging gregor-python",
        "sudo systemctl restart 'gregor-*'",
        "sudo systemctl stop gregor-*",
        "sudo systemctl restart gregor-{api,python}",
        "sudo -n systemctl restart gregor-api",
        "sudo -u root systemctl stop gregor-python",
        "systemctl --no-block restart gregor-api",
        "/usr/bin/systemctl restart gregor-api",
        "ssh henemm sudo systemctl restart gregor-api",
        "ssh -p 22 henemm 'sudo -n systemctl restart gregor-api'",
        'sh -c "sudo systemctl restart gregor-api"',
        "bash -lc 'systemctl stop gregor-frontend'",
        "cd ~/gregor_zwanzig && sudo systemctl restart gregor-api",
        "true; sudo systemctl kill gregor-python",
        "false || sudo systemctl mask gregor-frontend",
        "echo x | sudo systemctl disable gregor-api",
        "echo start\nsudo systemctl restart gregor-api",
        "echo $(sudo systemctl restart gregor-api)",
    ],
)
def test_ac3_listen_muster_wrapper_verkettung_blocken(command):
    res = _run(command)
    assert res.returncode == 2, (command, res.stderr)


# AC-4
@pytest.mark.parametrize(
    "command",
    [
        "sudo systemctl restart gregor-api-staging",
        "sudo systemctl restart gregor-python-staging",
        "sudo systemctl restart gregor-frontend-staging",
        "sudo systemctl restart gregor-api-staging gregor-python-staging gregor-frontend-staging",
        "systemctl status gregor-api",
        "sudo systemctl start gregor-api",
        "journalctl -u gregor-api -n 50",
        "~/henemm-infra/scripts/deploy-gregor-prod.sh",
        "deploy-gregor-prod.sh && systemctl status gregor-api",
        "ssh henemm sudo systemctl restart gregor-api-staging",
    ],
)
def test_ac4_staging_status_start_journal_deploy_frei(command):
    res = _run(command)
    assert res.returncode == 0, (command, res.stderr)


# AC-5
@pytest.mark.parametrize(
    "command",
    [
        'grep "systemctl restart gregor-api" docs/reference/operations_playbook.md',
        "echo 'sudo systemctl restart gregor-api'",
        'gh issue comment 3998 --body "sudo systemctl restart gregor-api blockt jetzt"',
        'git commit -m "fix: systemctl stop gregor-python wird gesperrt"',
        "rg -n 'systemctl (stop|restart) gregor-api' .claude",
    ],
)
def test_ac5_textfundstellen_frei(command):
    res = _run(command)
    assert res.returncode == 0, (command, res.stderr)


# AC-6
@pytest.mark.parametrize(
    "command",
    [
        "PROD_NEUSTART=ja sudo systemctl restart gregor-api",
        "PROD_NEUSTART=ja sudo systemctl stop gregor-python gregor-api gregor-frontend",
        "cd ~/gregor_zwanzig && PROD_NEUSTART=ja sudo systemctl restart gregor-api",
        "ssh henemm PROD_NEUSTART=ja sudo systemctl restart gregor-api",
    ],
)
def test_ac6_notausweg_erlaubt(command):
    res = _run(command)
    assert res.returncode == 0, (command, res.stderr)


def test_ac6_falscher_notausweg_wert_blockt():
    res = _run("PROD_NEUSTART=nein sudo systemctl restart gregor-api")
    assert res.returncode == 2, res.stderr


# AC-7
@pytest.mark.parametrize(
    "stdin",
    [
        "",
        "kein json",
        "[]",
        '{"tool_name": "Bash"}',
        '{"tool_name": "Bash", "tool_input": {}}',
        '{"tool_name": "Bash", "tool_input": {"command": 42}}',
        '{"tool_name": "Bash", "tool_input": {"command": "echo \\"offen"}}',
    ],
)
def test_ac7_ungueltige_eingabe_exit0_ohne_traceback(stdin):
    res = _run_raw(stdin)
    assert res.returncode == 0, res.stderr
    assert "Traceback" not in res.stderr


# AC-8
def test_ac8_settings_verdrahtet_mit_existenzpruefung():
    befehl = _settings_befehl()
    assert 'if [ -f "${CLAUDE_PROJECT_DIR}/.claude/hooks/prod_restart_gate.py" ]' in befehl
    assert HOOK.is_file()


def test_ac8_settings_eintrag_blockt_und_fehlende_datei_ist_frei(tmp_path):
    """Der echte settings-Befehl: mit Datei blockt er, ohne Datei laeuft er durch."""
    befehl = _settings_befehl()
    payload = json.dumps(
        {"tool_name": "Bash", "tool_input": {"command": "sudo systemctl restart gregor-api"}}
    )
    pfad = "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"
    mit = subprocess.run(
        ["bash", "-c", befehl], input=payload, capture_output=True, text=True,
        env={"CLAUDE_PROJECT_DIR": str(REPO_ROOT), "PATH": pfad}, timeout=20,
    )
    assert mit.returncode == 2, mit.stderr
    ohne = subprocess.run(
        ["bash", "-c", befehl], input=payload, capture_output=True, text=True,
        env={"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": pfad}, timeout=20,
    )
    assert ohne.returncode == 0, ohne.stderr


# Adversary-Befunde F001-F005: Umgehungen, die blocken muessen
@pytest.mark.parametrize(
    "command",
    [
        # F001: Kommentare duerfen Folgezeilen nicht verschlucken
        "# Rollback\nsudo systemctl restart gregor-api",
        "echo a # c\nsystemctl restart gregor-api",
        # F002: Apostroph im Heredoc darf die Pruefung nicht abschalten
        "cat <<EOF\nit's\nEOF\nsystemctl restart gregor-api",
        "echo \"offen\nsystemctl restart gregor-api",
        "sudo systemctl restart gregor-api # don't",
        "cd ~/x && systemctl stop gregor-python # it's ok",
        # F004: Schluesselwoerter vor dem Befehl
        "if true; then systemctl restart gregor-api; fi",
        "if false; then :; else systemctl stop gregor-python; fi",
        "if false; then :; elif true; then systemctl stop gregor-python; fi",
        "for i in 1; do systemctl restart gregor-api; done",
        "while true; do sudo systemctl kill gregor-frontend; done",
        "{ systemctl restart gregor-api; }",
        "! systemctl restart gregor-api",
        "builtin command systemctl restart gregor-api",
        # F005: zusammengesetzte Flags, Wrapper mit Argumenten, su -c
        "sudo -nu root systemctl restart gregor-api",
        "timeout -s KILL 5 systemctl restart gregor-api",
        "ssh henemm -- systemctl restart gregor-api",
        'su -c "systemctl restart gregor-api"',
        'sudo su -c "systemctl restart gregor-api"',
        "sudo su root -c 'systemctl stop gregor-python'",
    ],
)
def test_adversary_umgehungen_blocken(command):
    res = _run(command)
    assert res.returncode == 2, (command, res.stderr)
    assert "Traceback" not in res.stderr


# F001/F003: Kommentare und Heredoc-Text sind kein Befehl
@pytest.mark.parametrize(
    "command",
    [
        "echo hi # systemctl restart gregor-api",
        "cat <<'EOF'\nsudo systemctl stop gregor-api\nEOF",
        "cat <<EOF > notiz.md\nsudo systemctl restart gregor-python\nEOF",
        "cat <<-EOF\n\tsudo systemctl restart gregor-api\n\tEOF",
        "gh pr create --title t --body \"$(cat <<'EOF'\nRollback: sudo systemctl restart gregor-api\nEOF\n)\"",
    ],
)
def test_adversary_kommentar_und_heredoc_frei(command):
    res = _run(command)
    assert res.returncode == 0, (command, res.stderr)


def test_heredoc_frei_aber_folgebefehl_blockt():
    res = _run("cat <<'EOF'\ntext\nEOF\nsudo systemctl restart gregor-api")
    assert res.returncode == 2, res.stderr


# Adversary-Runde 2: F008 Heredoc an eine Shell ist ein Befehl, F009 `<<` ohne Heredoc
@pytest.mark.parametrize(
    "command",
    [
        "bash <<EOF\nsystemctl restart gregor-api\nEOF",
        "sh <<'EOF'\nsudo systemctl stop gregor-python\nEOF",
        "zsh <<-EOF\n\tsystemctl restart gregor-frontend\n\tEOF",
        "sudo bash <<EOF\nsystemctl restart gregor-api\nEOF",
        "ssh henemm <<EOF\nsudo systemctl restart gregor-api\nEOF",
        "ssh henemm 'bash -s' <<EOF\nsudo systemctl restart gregor-api\nEOF",
        "echo $((1<<2)); systemctl stop gregor-api",
        "x=$((1 << 3)) && sudo systemctl restart gregor-api",
        "cat <<EOF\nkeine Endmarke\nsystemctl restart gregor-api",
    ],
)
def test_adversary_runde2_umgehungen_blocken(command):
    res = _run(command)
    assert res.returncode == 2, (command, res.stderr)


@pytest.mark.parametrize(
    "command",
    [
        "bash <<EOF\nsystemctl restart gregor-api-staging\nEOF",
        "git commit -F - <<'EOF'\nfix: systemctl restart gregor-api gesperrt\nEOF",
        "cat <<EOF > run.sh\nsystemctl restart gregor-api\nEOF",
    ],
)
def test_adversary_runde2_heredoc_frei(command):
    res = _run(command)
    assert res.returncode == 0, (command, res.stderr)
