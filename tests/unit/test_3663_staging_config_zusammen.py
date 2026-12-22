"""#3663 Gemeinsame Staging-Config für die Playwright-Scheiben 1895, 2213, 1393.

Spec: docs/specs/modules/feat_3663_staging_config_zusammen.md

Nachweis über die echten Werkzeuge, ohne Netz und ohne Mocks:
- `playwright test --list --reporter=json` lädt die Config wie der echte Lauf
  (Projekte, Fälle, Timeouts, workers),
- die Projekt-`use`-Optionen (actionTimeout, storageState) und `dependencies`
  liefert der JSON-Reporter nicht; sie kommen aus der per jiti geladenen Config
  (dasselbe Modul, das Playwright ausführt).
Ohne `frontend/node_modules` werden die Runner-Fälle übersprungen (wie #2243).
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND = REPO_ROOT / "frontend"
E2E = FRONTEND / "e2e"
NODE_MODULES = FRONTEND / "node_modules"
PLAYWRIGHT_BIN = NODE_MODULES / ".bin" / "playwright"

NEUE_CONFIG = "playwright.staging-gemeinsam.config.ts"
SETUP_1895 = "frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts"
STORAGE_1895 = "e2e/playwright/.auth/staging-1895.json"

SPEC_JE_PROJEKT = {
    "1895": "gewitter-absolutregel-gesperrt.spec.ts",
    "2213": "etappen-bauliche-aenderung-speichert.spec.ts",
    "1393": "fix-1393-stage-cascade.staging.spec.ts",
    "2935": "amtliche-warnungen-neuanlage-2935.staging.spec.ts",
}

GELOESCHT = [
    "frontend/playwright.1895.staging.config.ts",
    "frontend/playwright.2213.staging.config.ts",
    "frontend/e2e/playwright.fix-1393.staging.config.ts",
    "frontend/e2e/fix-2213-bauliche-aenderung.staging.setup.ts",
    "frontend/e2e/fix-1393-stage-cascade.staging.setup.ts",
]

ALTE_NAMEN = [
    "playwright.1895.staging.config",
    "playwright.2213.staging.config",
    "playwright.fix-1393.staging.config",
    "fix-2213-bauliche-aenderung.staging.setup",
    "fix-1393-stage-cascade.staging.setup",
    "staging-2213.json",
    "staging-1393.json",
]

DUMMY_ENV = {"GZ_VALIDATOR_USER": "dummy-user", "GZ_VALIDATOR_PASS": "dummy-pass"}


def _env() -> dict:
    import os

    env = dict(os.environ)
    env.update(DUMMY_ENV)
    env.pop("GZ_SVELTE_BASE", None)
    return env


def _brauche_node_modules():
    if not PLAYWRIGHT_BIN.exists():
        pytest.skip("frontend/node_modules fehlt (npm ci) — Runner-Nachweis nur mit Playwright")


def _list_json(config: str) -> dict:
    _brauche_node_modules()
    proc = subprocess.run(
        [str(PLAYWRIGHT_BIN), "test", "--list", "-c", config, "--reporter=json"],
        cwd=FRONTEND,
        env=_env(),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, f"--list -c {config} scheitert:\n{(proc.stdout + proc.stderr)[-3000:]}"
    return json.loads(proc.stdout)


_JITI_LADER = r"""
import { createJiti } from 'jiti';
const jiti = createJiti(import.meta.url);
const cfg = await jiti.import(process.argv[1], { default: true });
console.log(JSON.stringify(cfg, (k, v) => (v instanceof RegExp ? v.source : v)));
"""


def _geladene_config(config: str) -> dict:
    _brauche_node_modules()
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", _JITI_LADER, f"./{config}"],
        cwd=FRONTEND,
        env=_env(),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, f"Config {config} lädt nicht:\n{proc.stderr[-3000:]}"
    return json.loads(proc.stdout)


def _faelle_je_projekt(report: dict) -> dict[str, set[str]]:
    """Projektname -> Menge der Spec-Dateinamen, deren Fälle gelistet sind."""
    out: dict[str, set[str]] = {}

    def walk(suite: dict, datei: str):
        datei = suite.get("file") or datei
        for spec in suite.get("specs", []):
            for t in spec.get("tests", []):
                out.setdefault(t["projectName"], set()).add(Path(spec.get("file") or datei).name)
        for s in suite.get("suites", []):
            walk(s, datei)

    for s in report.get("suites", []):
        walk(s, "")
    return out


# ---------------------------------------------------------------- AC-1 / Test 1


def test_ac1_neue_config_listet_drei_specs_je_eigenes_projekt():
    assert (FRONTEND / NEUE_CONFIG).exists(), f"{NEUE_CONFIG} fehlt"
    report = _list_json(NEUE_CONFIG)
    faelle = _faelle_je_projekt(report)
    for projekt, spec in SPEC_JE_PROJEKT.items():
        assert faelle.get(projekt) == {spec}, (
            f"Projekt {projekt}: erwartet nur Fälle aus {spec}, gelistet {faelle.get(projekt)}"
        )
    assert "fix-1895-modus-rueckbau.staging.setup.ts" in faelle.get("setup", set()), (
        f"Setup-Projekt führt nicht das 1895-Setup aus: {faelle.get('setup')}"
    )
    assert set(faelle) == {"setup", *SPEC_JE_PROJEKT}, f"Unerwartete Projekte: {sorted(faelle)}"


# ---------------------------------------------------------------- AC-1/2 / Test 2


def test_ac2_timeouts_und_workers_aus_dem_runner():
    report = _list_json(NEUE_CONFIG)
    cfg = report["config"]
    assert cfg["workers"] == 1, f"workers muss 1 sein (Trips unter demselben Konto), ist {cfg['workers']}"
    timeouts = {p["name"]: p["timeout"] for p in cfg["projects"]}
    assert timeouts.get("1393") == 180_000, f"1393-timeout: {timeouts.get('1393')}"
    assert timeouts.get("1895") == 60_000, f"1895-timeout: {timeouts.get('1895')}"
    assert timeouts.get("2213") == 60_000, f"2213-timeout: {timeouts.get('2213')}"


def _wirksame_use(cfg: dict, projekt: dict) -> dict:
    return {**cfg.get("use", {}), **projekt.get("use", {})}


def test_ac1_ac2_projektoptionen_setup_storage_action_timeout():
    cfg = _geladene_config(NEUE_CONFIG)
    projekte = {p["name"]: p for p in cfg["projects"]}
    assert "fix-1895-modus-rueckbau" in str(projekte["setup"]["testMatch"])
    for name in SPEC_JE_PROJEKT:
        p = projekte[name]
        use = _wirksame_use(cfg, p)
        assert p.get("dependencies") == ["setup"], f"{name}: dependencies {p.get('dependencies')}"
        assert use.get("storageState") == STORAGE_1895, f"{name}: storageState {use.get('storageState')}"
        if name in ("1393", "2935"):  # 2935 (#3730) traegt dieselbe Schranke wie 1393
            assert use.get("actionTimeout") == 15_000, f"{name}: actionTimeout {use.get('actionTimeout')}"
            assert use.get("screenshot") == "only-on-failure", f"{name}: screenshot {use.get('screenshot')}"
        else:
            assert use.get("actionTimeout") in (None, 0), (
                f"{name}: actionTimeout darf nur für 1393/2935 gelten, ist {use.get('actionTimeout')}"
            )


# ---------------------------------------------------------------- AC-3 / Test 3, 4


def test_ac3_alte_configs_und_setups_geloescht():
    noch_da = [f for f in GELOESCHT if (REPO_ROOT / f).exists()]
    assert noch_da == [], f"Noch vorhanden: {noch_da}"


def _ausfuehrbare_frontend_dateien() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "frontend"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [REPO_ROOT / f for f in out if Path(f).suffix in {".ts", ".json", ".sh", ".py"} and (REPO_ROOT / f).is_file()]


def test_ac3_keine_verweise_auf_alte_namen():
    funde: dict[str, list[str]] = {}
    for p in _ausfuehrbare_frontend_dateien():
        text = p.read_text(encoding="utf-8", errors="ignore")
        treffer = [n for n in ALTE_NAMEN if n in text]
        if treffer:
            funde[str(p.relative_to(REPO_ROOT))] = treffer
    assert funde == {}, f"Verweise auf alte Configs/Setups/Auth-Dateien: {funde}"


# ---------------------------------------------------------------- AC-4 / Test 5


def test_ac4_raeumlauf_1393_nutzt_gemeinsame_storage_datei():  # doc-compliance-test
    # Der Räumlauf (afterAll) läuft außerhalb der Projekt-`use`; sein Pfad steht
    # als AUTH_FILE in der Spec und wird hier wie zur Laufzeit aufgelöst.
    spec = (E2E / "fix-1393-stage-cascade.staging.spec.ts").read_text(encoding="utf-8")
    m = re.search(r"const AUTH_FILE\s*=\s*path\.join\(__dirname,\s*([^)]*)\)", spec)
    assert m, "AUTH_FILE-Definition in der 1393-Spec nicht gefunden"
    teile = re.findall(r"'([^']*)'", m.group(1))
    aufgeloest = (E2E.joinpath(*teile)).resolve()
    erwartet = (FRONTEND / STORAGE_1895).resolve()
    assert aufgeloest == erwartet, f"Räumlauf liest {aufgeloest}, erwartet {erwartet}"
    assert "storageState: AUTH_FILE" in spec, "Räumlauf nutzt AUTH_FILE nicht mehr"


# ---------------------------------------------------------------- AC-5 / Test 5


def _basis_ref() -> str:
    for ref in ("origin/main", "main"):
        if subprocess.run(["git", "rev-parse", "--verify", "-q", ref], cwd=REPO_ROOT, capture_output=True).returncode == 0:
            return ref
    pytest.skip("kein main-Ref für den Vergleich vorhanden")


def test_ac5_setup_1895_unveraendert_gegenueber_main():
    ref = _basis_ref()
    basis = subprocess.run(
        ["git", "show", f"{ref}:{SETUP_1895}"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout
    assert (REPO_ROOT / SETUP_1895).read_text(encoding="utf-8") == basis, "1895-Setup wurde verändert"


def test_ac5_weitere_1895_configs_bleiben_auflistbar():
    nutzer = sorted(
        p.name
        for p in FRONTEND.glob("playwright.*.config.ts")
        if p.name != NEUE_CONFIG and "fix-1895-modus-rueckbau" in p.read_text(encoding="utf-8")
    )
    assert len(nutzer) >= 3, f"Zu wenige weitere Nutzer des 1895-Setups gefunden: {nutzer}"
    for config in nutzer[:3]:
        report = _list_json(config)
        assert any(p["name"] == "setup" for p in report["config"]["projects"]), f"{config}: kein Setup-Projekt"
