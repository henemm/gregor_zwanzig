"""#3866: Die Zeitgrenze des Volllaufs steht unter dem Schlüssel, den qa_gate.py liest."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _plugin_hooks_dir() -> "Path | None":
    reg = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(reg.read_text())
    except (OSError, ValueError):
        return None
    for key, entries in data.get("plugins", {}).items():
        if key.startswith("agent-os-openspec@") and entries:
            hooks = Path(entries[0]["installPath"]) / "core" / "hooks"
            if (hooks / "qa_gate.py").is_file():
                return hooks
    return None


def test_openspec_yaml_nutzt_run_timeout_schluessel():
    section = yaml.safe_load((ROOT / "openspec.yaml").read_text())["qa_gate"]
    assert section["run_timeout"] == 4500  # #2901: unter Last reichten 3000 s nicht
    assert "timeout" not in section  # toter Schlüssel, wird nie gelesen


def test_qa_gate_liefert_4500_statt_540(tmp_path):
    hooks = _plugin_hooks_dir()
    if hooks is None:
        pytest.skip("Plugin agent-os-openspec nicht installiert")
    code = ("import sys; sys.path.insert(0, %r); import qa_gate; "
            "print(qa_gate._run_config(None)[1])" % str(hooks))
    # Kopie in ein Nicht-Git-Verzeichnis: im Worktree löst der Loader sonst auf das Haupt-Repo auf
    (tmp_path / "openspec.yaml").write_text((ROOT / "openspec.yaml").read_text())
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, env=env,
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip().splitlines()[-1] == "4500", out.stdout + out.stderr
