"""Renderer-Gate verlangt den Abweichungs-Nachweis, fremder Mailtyp ist kein
Bestehen (Issue #3627, Epic #3585, Scheibe S3).

Rot-Nachweis aus Werkzeugsicht:
- Das Renderer-Mail-Gate laesst heute den Commit eines Alarm-Renderers
  (``src/output/renderers/alert/*.py`` ausser ``official_alerts.py``) mit nur
  einem Radar-Nachweis durch, obwohl dieselben Renderer den Abweichungs-Alarm
  erzeugen (AC-1, AC-3).
- Radar- und Warn-Pruefer melden bei fremdem oder fehlendem
  ``X-GZ-Mail-Type`` heute Exit 0 und ``passed: true`` (AC-5, AC-6).

Testaufbau (Vorbild: tests/tdd/test_compare_mail_gate_nachweis.py,
tests/tdd/test_validator_log_unique_filenames.py): echte Hook-Kopien in einem
Wegwerf-Git-Repo bzw. in einem Temp-Baum ohne Git, echte Nachweis-Dateien,
echte ``.eml``-Dateien, Hooks als Unterprozess. Kein Mock, kein Netz, kein
Schreiben in das echte ``.claude/workflows/_log`` des Projekts.

Spec: docs/specs/modules/fix_3627_alarm_gate_abweichung.md

#3628 (S4, AC-9, docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md): Radar- und
Warn-Nachweise zaehlen nur mit ``einstellung_geprueft: true``; die Bestandslaeufe schreiben
diese Zeile jetzt standardmaessig (``_radar_log``/``_official_log``).
"""
from __future__ import annotations

# Plugin-Sonde (#1196, Vorbild test_issue_811_renderer_gate.py): die Hooks
# laufen ueber hook_utils, einen Shim auf das installierte
# agent-os-openspec-Plugin. Ohne Plugin sauber ueberspringen statt rot.
import importlib.util as _gz_ilu
from pathlib import Path as _GzPath

import pytest as _gz_pytest

_gz_hook_utils = _GzPath(__file__).resolve().parents[2] / ".claude" / "hooks" / "hook_utils.py"
try:
    _gz_spec = _gz_ilu.spec_from_file_location("_gz_hook_utils_probe_3627", _gz_hook_utils)
    _gz_mod = _gz_ilu.module_from_spec(_gz_spec)
    _gz_spec.loader.exec_module(_gz_mod)
except ImportError as _gz_exc:
    _gz_pytest.skip(
        f"agent-os-openspec-Plugin fehlt ({_gz_exc}) — Hook-Suite braucht die "
        "installierten Server-Hooks (#1196)",
        allow_module_level=True,
    )

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_HOOKS = _ROOT / ".claude" / "hooks"
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_WF = "fix-3627-gate-test"
_RENDER = "src/output/renderers/alert/render.py"
_OFFICIAL = "src/output/renderers/alert/official_alerts.py"


# ---------------------------------------------------------------------------
# Gemeinsame Helfer
# ---------------------------------------------------------------------------

def _env(workflow: str | None = _WF) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GZ_")}
    for k in ("OPENSPEC_ACTIVE_WORKFLOW", "CLAUDE_TOOL_INPUT", "GIT_DIR", "GIT_WORK_TREE"):
        env.pop(k, None)
    if workflow is not None:
        env["OPENSPEC_ACTIVE_WORKFLOW"] = workflow
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _copy_hooks(ziel: Path) -> Path:
    hooks = ziel / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    for py in _HOOKS.glob("*.py"):
        shutil.copy(py, hooks / py.name)
    return hooks


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


# ---------------------------------------------------------------------------
# Gate: Wegwerf-Git-Repo mit gestagtem Alarm-Renderer
# ---------------------------------------------------------------------------

@pytest.fixture
def repo(tmp_path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _copy_hooks(repo)
    (repo / ".claude" / "workflows" / "_log").mkdir(parents=True)
    (repo / "README").write_text("init\n")
    _git(repo, "init")
    _git(repo, "config", "user.email", "t@t.de")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "baseline")
    state = {"name": _WF, "phase": "phase6_implement", "issue": 3627, "gates": {}}
    (repo / ".claude" / "workflows" / f"{_WF}.json").write_text(json.dumps(state))
    return repo


def _stage(repo: Path, rel: str, alter_s: float = 3600.0) -> None:
    """Alarm-Renderer anlegen, mtime in die Vergangenheit legen, stagen."""
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Alarm-Renderer (Wegwerf-Repo #3627)\n")
    t = time.time() - alter_s
    os.utime(p, (t, t))
    _git(repo, "add", rel)


def _write_log(repo: Path, kind: str, validator: str, *, passed: bool = True,
               workflow: str = _WF, vat_offset_s: float = 0.0,
               einstellung: bool | None = None) -> Path:
    """Echte Nachweis-Datei im Format der Validatoren (naives UTC validated_at).

    ``einstellung``: Zeile ``einstellung_geprueft: true|false`` (#3628, S4); ``None`` = Zeile
    fehlt (Format der Prüfer vor S4 bzw. des Abweichungs-Prüfers)."""
    vat = (datetime.now(timezone.utc) + timedelta(seconds=vat_offset_s)).replace(tzinfo=None)
    zeilen = [
        f"validator: {validator}",
        f"validated_at: '{vat.isoformat()}'",
        f"workflow_id: '{workflow}'",
        f"passed: {str(passed).lower()}",
        "error_count: 0",
        "errors: []",
        "warnings: []",
    ]
    if einstellung is not None:
        zeilen.append(f"einstellung_geprueft: {str(einstellung).lower()}")
    stempel = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    p = repo / ".claude" / "workflows" / "_log" / f"{stempel}_{workflow}_{kind}.yaml"
    p.write_text("\n".join(zeilen) + "\n")
    return p


def _radar_log(repo: Path, **kw) -> Path:
    """Radar-Nachweis; seit #3628 (S4) standardmaessig MIT Einstellungs-Abgleich."""
    kw.setdefault("einstellung", True)
    return _write_log(repo, "radar_alert_validation", "radar_alert_mail_validator", **kw)


def _deviation_log(repo: Path, **kw) -> Path:
    return _write_log(repo, "deviation_alert_validation", "deviation_alert_mail_validator", **kw)


def _official_log(repo: Path, **kw) -> Path:
    """Warn-Nachweis; seit #3628 (S4) standardmaessig MIT Einstellungs-Abgleich."""
    kw.setdefault("einstellung", True)
    return _write_log(repo, "official_alert_validation", "official_alert_mail_validator", **kw)


def _gate(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(repo / ".claude" / "hooks" / "renderer_mail_gate.py")],
        cwd=repo, capture_output=True, text=True, env=_env(),
        input=json.dumps({"tool_input": {"command": "git commit -m wip"}}),
        timeout=120,
    )


# --- AC-1 -------------------------------------------------------------------

def test_ac1_gate_blocks_alert_renderer_with_only_radar_nachweis(repo):
    """Given render.py gestaged, frischer bestandener Radar-Nachweis, kein
    Abweichungs-Nachweis / When Commit / Then Exit 2, Meldung nennt den
    fehlenden Abweichungs-Nachweis samt Abhilfe."""
    _stage(repo, _RENDER)
    _radar_log(repo)

    r = _gate(repo)

    assert r.returncode == 2, (
        f"Gate muss ohne Abweichungs-Nachweis blockieren (Exit 2), bekam "
        f"Exit {r.returncode}. stderr={r.stderr!r}"
    )
    meldung = r.stderr
    assert "deviation_alert_mail_validator" in meldung, (
        f"Meldung muss den fehlenden Abweichungs-Nachweis nennen: {meldung!r}"
    )
    assert "send_gate_test_mails.py" in meldung, (
        f"Abhilfe muss den Testmail-Weg (send_gate_test_mails.py) nennen: {meldung!r}"
    )
    assert ".claude/hooks/deviation_alert_mail_validator.py" in meldung, (
        f"Abhilfe muss den Aufrufpfad des Abweichungs-Pruefers nennen: {meldung!r}"
    )
    for teil in ("--konfig", "--kontext", "--subject-contains"):
        assert teil in meldung, (
            f"Abhilfe muss den Pruefaufruf mit {teil} nennen: {meldung!r}"
        )
    assert "radar_alert_mail_validator.py-Erfolgsnachweis fehlt" not in meldung, (
        f"Radar-Nachweis ist vorhanden und darf nicht als fehlend gemeldet werden: {meldung!r}"
    )


# --- AC-2 -------------------------------------------------------------------

def test_ac2_gate_allows_alert_renderer_with_both_fresh_nachweise(repo):
    """Given render.py gestaged, Radar- UND Abweichungs-Nachweis frisch,
    bestanden, richtiger Workflow / When Commit / Then Exit 0."""
    _stage(repo, _RENDER)
    _radar_log(repo)
    _deviation_log(repo)

    r = _gate(repo)

    assert r.returncode == 0, (
        f"Gate muss mit beiden frischen Nachweisen erlauben, bekam Exit "
        f"{r.returncode}. stderr={r.stderr!r}"
    )


# --- AC-3 -------------------------------------------------------------------

@pytest.mark.parametrize(
    "fall,kw",
    [
        # validated_at zwei Stunden alt, Renderer nur eine Stunde alt -> veraltet
        ("veraltet", {"vat_offset_s": -7200.0}),
        ("passed_false", {"passed": False}),
        ("fremder_workflow", {"workflow": "anderer-workflow-3627"}),
    ],
)
def test_ac3_gate_blocks_invalid_deviation_nachweis(repo, fall, kw):
    """Given render.py gestaged, Radar-Nachweis gueltig, Abweichungs-Nachweis
    veraltet / passed: false / fremder Workflow / When Commit / Then Exit 2
    mit dem Abweichungs-Nachweis als Grund."""
    _stage(repo, _RENDER)
    _radar_log(repo)
    _deviation_log(repo, **kw)

    r = _gate(repo)

    assert r.returncode == 2, (
        f"[{fall}] Gate muss bei ungueltigem Abweichungs-Nachweis blockieren "
        f"(Exit 2), bekam Exit {r.returncode}. stderr={r.stderr!r}"
    )
    assert "deviation_alert_mail_validator" in r.stderr, (
        f"[{fall}] Meldung muss den Abweichungs-Nachweis als Grund nennen: {r.stderr!r}"
    )


def _deviation_log_roh(repo: Path, vat_zeile: str | None) -> Path:
    """Bestandener Abweichungs-Nachweis des aktiven Workflows mit frei
    waehlbarer (oder fehlender) validated_at-Zeile (Fail-safe-Pfad)."""
    zeilen = ["validator: deviation_alert_mail_validator"]
    if vat_zeile is not None:
        zeilen.append(vat_zeile)
    zeilen += [f"workflow_id: '{_WF}'", "passed: true", "error_count: 0", "errors: []"]
    stempel = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    p = repo / ".claude" / "workflows" / "_log" / f"{stempel}_{_WF}_deviation_alert_validation.yaml"
    p.write_text("\n".join(zeilen) + "\n")
    return p


@pytest.mark.parametrize(
    "fall,vat_zeile",
    [("ohne_validated_at", None), ("validated_at_kaputt", "validated_at: 'kaputt'")],
)
def test_ac3_gate_blocks_deviation_nachweis_without_valid_timestamp(repo, fall, vat_zeile):
    """Given render.py gestaged, Radar-Nachweis gueltig, Abweichungs-Nachweis
    bestanden und vom aktiven Workflow, aber ohne bzw. mit unlesbarem
    validated_at / When Commit / Then Exit 2 (fail-safe) mit dem
    Abweichungs-Nachweis als Grund (#3627 F001)."""
    _stage(repo, _RENDER)
    _radar_log(repo)
    _deviation_log_roh(repo, vat_zeile)

    r = _gate(repo)

    assert r.returncode == 2, (
        f"[{fall}] Abweichungs-Nachweis ohne gueltiges validated_at muss blockieren, "
        f"bekam Exit {r.returncode}. stderr={r.stderr!r}"
    )
    assert "deviation_alert_mail_validator" in r.stderr, (
        f"[{fall}] Meldung muss den Abweichungs-Nachweis nennen: {r.stderr!r}"
    )


def test_ac3_gate_blocks_when_newest_deviation_run_failed(repo):
    """Given render.py gestaged, Radar-Nachweis gueltig, ein aelterer
    bestandener und ein juengerer gescheiterter Abweichungs-Lauf (gleicher
    Workflow, beide frischer als die Datei) / When Commit / Then Exit 2:
    der juengste Lauf zaehlt, ein frueherer Erfolg verdeckt ihn nicht
    (#3627 F002)."""
    _stage(repo, _RENDER)
    _radar_log(repo)
    alt = _deviation_log(repo)
    neu = _deviation_log(repo, passed=False)
    # Reihenfolge der Laeufe eindeutig ueber die Datei-mtime festlegen.
    jetzt = time.time()
    os.utime(alt, (jetzt - 60, jetzt - 60))
    os.utime(neu, (jetzt - 10, jetzt - 10))

    r = _gate(repo)

    assert r.returncode == 2, (
        f"Juengster Abweichungs-Lauf gescheitert -> Gate muss blockieren, bekam "
        f"Exit {r.returncode}. stderr={r.stderr!r}"
    )
    assert "deviation_alert_mail_validator" in r.stderr, r.stderr


# --- AC-4 -------------------------------------------------------------------

def test_ac4_official_alerts_alone_needs_no_deviation_nachweis(repo):
    """Given nur official_alerts.py gestaged, Warn-Nachweis frisch und
    bestanden, kein Abweichungs-Nachweis / When Commit / Then Exit 0."""
    _stage(repo, _OFFICIAL)
    _official_log(repo)

    r = _gate(repo)

    assert r.returncode == 0, (
        f"official_alerts.py allein darf keinen Abweichungs-Nachweis verlangen, "
        f"bekam Exit {r.returncode}. stderr={r.stderr!r}"
    )


# --- AC-7 (Gate) ------------------------------------------------------------

def test_ac7_gate_still_blocks_alert_renderer_without_radar_nachweis(repo):
    """Bestandsverhalten: Abweichungs-Nachweis allein ersetzt den Radar-
    Nachweis nicht -- ohne Radar-Nachweis bleibt der Commit gesperrt."""
    _stage(repo, _RENDER)
    _deviation_log(repo)

    r = _gate(repo)

    assert r.returncode == 2, (
        f"Ohne Radar-Nachweis muss das Gate weiter blockieren, bekam Exit "
        f"{r.returncode}. stderr={r.stderr!r}"
    )
    assert "radar_alert_mail_validator" in r.stderr, r.stderr


def test_ac7_gate_still_blocks_official_alerts_without_official_nachweis(repo):
    """Bestandsverhalten: official_alerts.py ohne Warn-Nachweis bleibt gesperrt."""
    _stage(repo, _OFFICIAL)

    r = _gate(repo)

    assert r.returncode == 2, (
        f"Ohne Warn-Nachweis muss das Gate weiter blockieren, bekam Exit "
        f"{r.returncode}. stderr={r.stderr!r}"
    )
    assert "official_alert_mail_validator" in r.stderr, r.stderr


# --- #3628 AC-9: Radar-/Warn-Nachweis zaehlt nur mit Einstellungs-Abgleich ---
# Spec: docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md (AC-9). Der Nachweis ist
# frisch, bestanden und vom aktiven Workflow; allein die Zeile ``einstellung_geprueft``
# entscheidet. Fehlt sie oder ist sie false -> Exit 2 mit Abhilfe-Pruefaufruf (--konfig).

_EINSTELLUNG_FAELLE = [(None, 2), (False, 2), (True, 0)]
_EINSTELLUNG_IDS = ["feld_fehlt", "false", "true"]


@pytest.mark.parametrize("einstellung,exit_soll", _EINSTELLUNG_FAELLE, ids=_EINSTELLUNG_IDS)
def test_3628_ac9_radar_nachweis_braucht_einstellungs_abgleich(repo, einstellung, exit_soll):
    """Given render.py gestaged, Abweichungs-Nachweis gueltig, Radar-Nachweis frisch und
    bestanden mit einstellung_geprueft fehlt/false/true / When Commit / Then Exit 2/2/0."""
    _stage(repo, _RENDER)
    _deviation_log(repo)
    _radar_log(repo, einstellung=einstellung)

    r = _gate(repo)

    assert r.returncode == exit_soll, (
        f"[einstellung_geprueft={einstellung!r}] Exit {exit_soll} erwartet, bekam "
        f"{r.returncode}. stderr={r.stderr!r}"
    )
    if exit_soll == 2:
        meldung = r.stderr
        assert "radar_alert_mail_validator" in meldung, meldung
        # Der Abweichungs-Nachweis ist gueltig: --konfig muss aus der Radar-Abhilfe stammen.
        assert "deviation_alert_mail_validator" not in meldung, meldung
        assert "send_gate_test_mails.py" in meldung and "--only radar" in meldung, (
            f"Abhilfe muss den Testmail-Weg (--only radar|radar-compare) nennen: {meldung!r}"
        )
        for teil in ("--konfig", "--kontext", "--subject-contains"):
            assert teil in meldung, f"Abhilfe muss den Pruefaufruf mit {teil} nennen: {meldung!r}"


@pytest.mark.parametrize("einstellung,exit_soll", _EINSTELLUNG_FAELLE, ids=_EINSTELLUNG_IDS)
def test_3628_ac9_warn_nachweis_braucht_einstellungs_abgleich(repo, einstellung, exit_soll):
    """Given official_alerts.py gestaged, Warn-Nachweis frisch und bestanden mit
    einstellung_geprueft fehlt/false/true / When Commit / Then Exit 2/2/0."""
    _stage(repo, _OFFICIAL)
    _official_log(repo, einstellung=einstellung)

    r = _gate(repo)

    assert r.returncode == exit_soll, (
        f"[einstellung_geprueft={einstellung!r}] Exit {exit_soll} erwartet, bekam "
        f"{r.returncode}. stderr={r.stderr!r}"
    )
    if exit_soll == 2:
        meldung = r.stderr
        assert "official_alert_mail_validator" in meldung, meldung
        assert "send_gate_test_mails.py" in meldung and "--only official" in meldung, (
            f"Abhilfe muss den Testmail-Weg (--only official|official-compare) nennen: {meldung!r}"
        )
        for teil in ("--konfig", "--kontext", "--subject-contains"):
            assert teil in meldung, f"Abhilfe muss den Pruefaufruf mit {teil} nennen: {meldung!r}"


def test_3628_ac9_juengster_radar_lauf_ohne_abgleich_blockt(repo):
    """Ein aelterer Lauf MIT Abgleich verdeckt einen juengeren OHNE Abgleich nicht: der
    juengste Nachweis zaehlt (Linie #3627 F002)."""
    _stage(repo, _RENDER)
    _deviation_log(repo)
    alt = _radar_log(repo, einstellung=True)
    neu = _radar_log(repo, einstellung=False)
    jetzt = time.time()
    os.utime(alt, (jetzt - 60, jetzt - 60))
    os.utime(neu, (jetzt - 10, jetzt - 10))

    r = _gate(repo)

    assert r.returncode == 2, f"bekam Exit {r.returncode}. stderr={r.stderr!r}"
    assert "radar_alert_mail_validator" in r.stderr, r.stderr


def _abhilfe_block(meldung: str, validator: str) -> str:
    """Abschnitt der Gate-Meldung ab ``  - <validator>.py`` bis zum naechsten Punkt."""
    start = meldung.index(f"  - {validator}.py")
    ende = meldung.find("\n  - ", start + 1)
    return meldung[start:ende if ende != -1 else len(meldung)]


def test_3628_ac9_abhilfe_je_nachweis_nennt_testmail_weg_und_pruefaufruf(repo):
    """Adversary F005: Radar- UND Warn-Nachweis ohne Abgleich -> JEDER Abhilfe-Abschnitt nennt
    selbst den Testmail-Weg (``send_gate_test_mails.py --only ...``) und den Pruefaufruf mit
    ``--konfig``/``--kontext``/``--subject-contains`` (nicht nur einer der beiden)."""
    _stage(repo, _RENDER)
    _stage(repo, _OFFICIAL)
    _deviation_log(repo)
    _radar_log(repo, einstellung=False)
    _official_log(repo, einstellung=False)

    r = _gate(repo)

    assert r.returncode == 2, f"bekam Exit {r.returncode}. stderr={r.stderr!r}"
    for validator, only in (("radar_alert_mail_validator", "--only radar"),
                            ("official_alert_mail_validator", "--only official")):
        block = _abhilfe_block(r.stderr, validator)
        for teil in ("send_gate_test_mails.py", only, f"{validator}.py --konfig", "--kontext",
                     "--subject-contains"):
            assert teil in block, f"Abhilfe fuer {validator} nennt {teil!r} nicht: {block!r}"


# ---------------------------------------------------------------------------
# Pruefer: echte .eml-Dateien, Hook-Kopie in einem Temp-Baum ohne Git
# ---------------------------------------------------------------------------

_RADAR_BODY = (
    "Leichter Regen ab ca. 14:30 (in ~5 Min).\n"
    "auf Etappe 3, km 12–24.\n\n"
    "Quelle: Radar (DWD).\n"
    "Du erhältst diese Warnung höchstens einmal in 2 Stunden."
)


def _radar_mail_bytes(mail_type: str | None) -> bytes:
    """Inhaltlich gueltige Radar-Alarm-Mail; nur der Typ-Kopf variiert."""
    msg = MIMEText(_RADAR_BODY, "plain", "utf-8")
    msg["Subject"] = "[GR20] Regen zieht auf – Etappe 3"
    msg["X-GZ-Lang"] = "de"  # Pflicht-Kopf des sprachfaehigen Renderers (#2681)
    if mail_type is not None:
        msg["X-GZ-Mail-Type"] = mail_type
    return msg.as_bytes()


def _official_mail_bytes(mail_type: str | None) -> bytes:
    """Echt gerenderte Standalone-Warnung ueber die Produktions-Pipeline;
    nur der Typ-Kopf variiert."""
    from output.channels.email import build_mime_message
    from output.renderers.alert.official_alerts import (
        OfficialAlertNotice,
        render_official_alert_mail_plain,
        render_warn_block,
    )
    from services.official_alerts.models import OfficialAlert

    vf = datetime(2026, 7, 12, 6, 0, tzinfo=timezone.utc)
    vt = datetime(2026, 7, 12, 20, 0, tzinfo=timezone.utc)
    notices = [OfficialAlertNotice(
        alert=OfficialAlert(
            source="geosphere_warn", hazard="extreme_heat", level=2,
            label="Hitzewarnung", valid_from=vf, valid_to=vt,
            region_label="Hermagor-Pressegger See",
        ),
        scope_label="gesamte Route", sms_scope="ges.Route",
        affected_chips=["gesamte Route"], free_chips=[],
    )]
    html = render_warn_block(
        notices, variant="standalone", source_label="GeoSphere Austria",
        stand_at="09:30", tz=timezone.utc,
    )
    plain = render_official_alert_mail_plain(
        notices, source_label="GeoSphere Austria", stand_at="09:30", tz=timezone.utc,
    )
    msg = build_mime_message(
        subject="[GR20] Amtliche Warnung — Hitze", body=html,
        from_addr="gregor_zwanzig@henemm.com", to_header="gregor-test@henemm.com",
        reply_to=None, html=True, plain_text_body=plain, mail_type="official-alert",
    )
    del msg["X-GZ-Mail-Type"]
    if mail_type is not None:
        msg["X-GZ-Mail-Type"] = mail_type
    return msg.as_bytes()


_PRUEFER = {
    "radar": ("radar_alert_mail_validator.py", "radar_alert_validation",
              "radar-alert", _radar_mail_bytes),
    "official": ("official_alert_mail_validator.py", "official_alert_validation",
                 "official-alert", _official_mail_bytes),
}


def _run_pruefer(tmp_path: Path, welcher: str, mail: bytes):
    """Pruefer-Kopie (Temp-Baum ohne Git) per --eml ausfuehren; liefert
    (Prozess, gelesene Logs)."""
    datei, kind, _typ, _bau = _PRUEFER[welcher]
    baum = tmp_path / "baum"
    hooks = _copy_hooks(baum)
    eml = tmp_path / "mail.eml"
    eml.write_bytes(mail)
    r = subprocess.run(
        [sys.executable, str(hooks / datei), "--eml", str(eml)],
        cwd=tmp_path, capture_output=True, text=True, env=_env(), timeout=120,
    )
    log_dir = baum / ".claude" / "workflows" / "_log"
    logs = sorted(log_dir.glob(f"*_{kind}.yaml")) if log_dir.exists() else []
    return r, [yaml.safe_load(p.read_text(encoding="utf-8")) for p in logs]


@pytest.mark.parametrize("welcher", ["radar", "official"])
@pytest.mark.parametrize("mail_type", ["trip-briefing", None], ids=["fremder_typ", "ohne_typ"])
def test_ac5_ac6_foreign_or_missing_mail_type_is_no_pass(tmp_path, welcher, mail_type):
    """AC-5 (Radar) / AC-6 (Warnung): Given echte .eml mit fremdem oder
    fehlendem X-GZ-Mail-Type / When der Pruefer sie per --eml prueft / Then
    Exit 1, Log passed: false, Meldung „kein Bestehen“."""
    _datei, _kind, _typ, bau = _PRUEFER[welcher]

    r, logs = _run_pruefer(tmp_path, welcher, bau(mail_type))
    ausgabe = r.stdout + r.stderr

    assert r.returncode == 1, (
        f"{welcher}: fremder/fehlender Mailtyp {mail_type!r} darf nicht bestehen "
        f"(Exit 1 erwartet), bekam Exit {r.returncode}. Ausgabe={ausgabe!r}"
    )
    assert len(logs) == 1, f"{welcher}: genau ein Log erwartet, gefunden {logs!r}"
    assert logs[0]["passed"] is False, (
        f"{welcher}: Log muss passed: false tragen, bekam {logs[0]!r}"
    )
    assert logs[0]["workflow_id"] == _WF, logs[0]
    assert "kein Bestehen" in ausgabe, (
        f"{welcher}: Meldung muss sagen, dass ein No-Op kein Bestehen ist: {ausgabe!r}"
    )
    if mail_type is not None:
        assert mail_type in ausgabe, (
            f"{welcher}: Meldung soll den fremden Typ {mail_type!r} nennen: {ausgabe!r}"
        )


# --- AC-7 (Pruefer) ---------------------------------------------------------

@pytest.mark.parametrize("welcher", ["radar", "official"])
def test_ac7_correct_mail_type_valid_mail_still_passes(tmp_path, welcher):
    """Bestandsverhalten: gueltige Mail mit richtigem Typ -> Exit 0, passed: true."""
    _datei, _kind, typ, bau = _PRUEFER[welcher]

    r, logs = _run_pruefer(tmp_path, welcher, bau(typ))

    assert r.returncode == 0, (
        f"{welcher}: gueltige {typ}-Mail muss bestehen, bekam Exit {r.returncode}. "
        f"Ausgabe={r.stdout + r.stderr!r}"
    )
    assert len(logs) == 1 and logs[0]["passed"] is True, logs


@pytest.mark.parametrize("welcher", ["radar", "official"])
def test_ac7_correct_mail_type_broken_mail_still_fails(tmp_path, welcher):
    """Bestandsverhalten: fehlerhafte Mail mit richtigem Typ -> Exit 1."""
    _datei, _kind, typ, _bau = _PRUEFER[welcher]
    msg = MIMEText("Fehler beim Rendern — leerer Body.", "plain", "utf-8")
    msg["Subject"] = "[GR20] Alarm"
    msg["X-GZ-Mail-Type"] = typ

    r, logs = _run_pruefer(tmp_path, welcher, msg.as_bytes())

    assert r.returncode == 1, (
        f"{welcher}: fehlerhafte {typ}-Mail muss scheitern, bekam Exit {r.returncode}. "
        f"Ausgabe={r.stdout + r.stderr!r}"
    )
    assert len(logs) == 1 and logs[0]["passed"] is False, logs
