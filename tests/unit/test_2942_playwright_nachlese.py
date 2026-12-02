"""#2942 Playwright-Nachlese nach #2243 — Zusicherungen AC-1 bis AC-7.

Spec: docs/specs/modules/feat_2942_playwright_nachlese.md

Die betroffenen Browser-Specs laufen in keiner Pflichtprüfung; Nachweis ist der
Abgleich der Spec-Dateien mit dem Quellcode in frontend/src (tote Testids,
tote Selektoren, harte Staging-Pfade). AC-8 (`npx playwright test --list`)
läuft als Prozesslauf in Phase 6 (Artefakt), nicht in dieser Kernschicht.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND = REPO_ROOT / "frontend"
E2E = FRONTEND / "e2e"
SRC = FRONTEND / "src"


def _src_text() -> str:
    """Produktiver Quellcode ohne Testdateien (Testdaten zählen nicht als UI)."""
    teile = []
    for p in SRC.rglob("*"):
        if p.suffix not in {".svelte", ".ts", ".js", ".json"} or not p.is_file():
            continue
        if "__tests__" in p.parts or ".test." in p.name or ".spec." in p.name:
            continue
        teile.append(p.read_text(encoding="utf-8"))
    return "\n".join(teile)


def _kommt_vor(token: str, text: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(token)}(?![\w-])", text) is not None


def _testfall(spec: str, titel_praefix: str) -> str:
    """Rumpf eines Top-Level-`test('<praefix>…` bis zum nächsten `test(`."""
    m = re.search(rf"\ntest\('{re.escape(titel_praefix)}.*?(?=\ntest\(|\Z)", spec, re.S)
    return m.group(0) if m else ""


def test_ac1_orts_vergleich_c1_geloescht_und_ui_fehlt():  # doc-compliance-test
    src = _src_text()
    assert "Meine Orte" not in src, "Seitenleiste 'Meine Orte' existiert wieder — Spec nicht löschen"
    assert not re.search(r"[>'\"]Vergleichen[<'\"]", src), "Knopf 'Vergleichen' existiert wieder"
    assert not (E2E / "orts-vergleich-c1.spec.ts").exists(), (
        "orts-vergleich-c1.spec.ts prüft eine Seitenleiste/einen Knopf, die es nicht mehr gibt"
    )


def test_ac2_orts_gruppen_c2_nutzt_location_group():  # doc-compliance-test
    spec = (E2E / "orts-gruppen-c2.spec.ts").read_text(encoding="utf-8")
    form = (SRC / "lib" / "components" / "LocationForm.svelte").read_text(encoding="utf-8")
    assert 'id="location-group"' in form
    assert "input#group" not in spec and 'input[name="group"]' not in spec
    assert "#location-group" in spec


def test_ac3_waypoints_editor_ohne_tote_faelle():  # doc-compliance-test
    spec = (E2E / "waypoints-editor.spec.ts").read_text(encoding="utf-8")
    src = _src_text()
    for tid in ("waypoint-confirm", "waypoint-reject"):
        assert tid not in src, f"{tid} existiert wieder im Quellcode"
        assert tid not in spec, f"waypoints-editor.spec.ts nutzt tote Testid {tid}"
    assert "waypoints-save-btn" not in spec
    for ac in ("AC-6:", "AC-10:", "AC-12:"):
        assert f"test('{ac}" not in spec, f"toter Fall {ac} noch vorhanden"


def test_ac3_waypoints_panel_von_keiner_route_eingebunden():
    """Begründung für AC-12: WaypointsPanel wird nirgends gerendert."""
    for p in SRC.rglob("*.svelte"):
        if p.name == "WaypointsPanel.svelte":
            continue
        assert "<WaypointsPanel" not in p.read_text(encoding="utf-8"), f"{p} rendert WaypointsPanel"


def test_ac4_waypoints_editor_ac11_behaelt_rename_delete():  # doc-compliance-test
    spec = (E2E / "waypoints-editor.spec.ts").read_text(encoding="utf-8")
    fall = _testfall(spec, "AC-11:")
    assert fall, "AC-11 fehlt"
    assert "waypoint-confirm" not in fall
    assert "waypoint-rename-0" in fall and "waypoint-delete-0" in fall


def test_ac5_trip_detail_overview_left_nur_lebende_testids():  # doc-compliance-test
    spec = (E2E / "trip-detail-overview-left.spec.ts").read_text(encoding="utf-8")
    src = _src_text()
    ids = set(re.findall(r"getByTestId\('([^']+)'\)", spec))
    assert ids, "keine statischen Testids gefunden"
    tote = sorted(t for t in ids if not _kommt_vor(t, src))
    assert not tote, f"Testids ohne Gegenstück in frontend/src: {tote}"


def test_ac6_feat880_ac6_ohne_harten_staging_pfad():  # doc-compliance-test
    spec = (E2E / "feat-880-autosave-overlay.spec.ts").read_text(encoding="utf-8")
    assert "staging-880.json" not in spec.split("import ", 1)[1], (
        "AC-6 lädt hart die Staging-Anmeldung; lokal ENOENT bzw. Staging-Cookies gegen localhost"
    )
    assert "project.use.storageState" in spec


def test_ac7_dirname_nur_ueber_import_meta_url():  # doc-compliance-test
    dateien = list(E2E.rglob("*.ts")) + list(FRONTEND.glob("playwright*.config.ts"))
    dateien = [d for d in dateien if "node_modules" not in d.parts]
    assert dateien
    nackt = [
        str(d.relative_to(REPO_ROOT))
        for d in dateien
        if "__dirname" in (t := d.read_text(encoding="utf-8"))
        and not ("import.meta.url" in t and "fileURLToPath" in t)
    ]
    assert not nackt, f"__dirname ohne ESM-Herleitung: {nackt}"
