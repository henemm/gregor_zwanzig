---
entity_id: feat_2942_playwright_nachlese
type: module
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: feat-2942-playwright-nachlese
tags: [playwright, e2e, test-infrastruktur]
---

# Playwright-Nachlese nach #2243 (Issue #2942)

## Approval

- [ ] Approved

## Purpose

Zieht die Reste der Playwright-Loeschscheibe #2243 nach: tote Browserpruefungen (Selektoren und Testids, die im Frontend nicht mehr existieren) werden entfernt oder repariert, ein hart verdrahteter Staging-Login in einer lokal laufenden Spec wird neutralisiert, und ein Waechter haelt fest, dass `__dirname` in ESM-Dateien sauber hergeleitet ist. Reine Test-Infrastruktur, keine Produktaenderung.

## Source

- **File:** `tests/unit/test_2942_playwright_nachlese.py` (neu), geaenderte Specs unter `frontend/e2e/`
- **Identifier:** Testmodul `test_2942_playwright_nachlese`

> Schicht: Frontend-Testcode (`frontend/e2e/`) plus Python-Unit-Test unter `tests/unit/`. Kein Go-/Python-Core-Code, keine Nutzerdaten, keine Kanaele betroffen. Trip/Ortsvergleich-Teilung nicht beruehrt (es entsteht keine neue Komponente).

## Estimated Scope

- **LoC:** ca. -150 / +80
- **Files:** 6
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/modules/rework_2243_playwright_loeschscheibe.md` | spec | Ursprung der Nachlese (Known Limitations) |
| `tests/unit/test_2243_playwright_loeschscheibe.py` | test | Vorlage und Muster fuer Abwesenheits-Pruefungen |
| `tests/unit/test_3374_tote_browserpruefungen_geloescht.py` | test | globbt alle Configs; darf nicht brechen |
| `frontend/src/lib/components/` (LocationForm.svelte u. a.) | source | Referenz, welche Testids/Selektoren real existieren |
| `frontend/playwright.config.ts` | config | lokales Config fuer `--list`-Nachweis |
| `.github/ci_e2e_specs.txt` | config | keine der Specs steht dort, CI bleibt unberuehrt (unveraendert) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/e2e/orts-vergleich-c1.spec.ts` | DELETE | alle 7 Faelle setzen Seitenleiste „Meine Orte" und Knopf „Vergleichen" voraus, beides fehlt in `frontend/src` |
| `frontend/e2e/orts-gruppen-c2.spec.ts` | MODIFY | Selektor `input#group, input[name="group"]` durch `#location-group` ersetzen, Kommentar korrigieren |
| `frontend/e2e/waypoints-editor.spec.ts` | MODIFY | AC-6, AC-10, AC-12 entfernen; in AC-11 vakuume `waypoint-confirm-0`-Zeile entfernen, Rename/Delete bleiben |
| `frontend/e2e/trip-detail-overview-left.spec.ts` | MODIFY | tote Testid `trip-overview` (AC-15) auf bestehenden Bereich umstellen |
| `frontend/e2e/feat-880-autosave-overlay.spec.ts` | MODIFY | AC-6: storageState aus `test.info().project.use.storageState` statt `staging-880.json` |
| `tests/unit/test_2942_playwright_nachlese.py` | CREATE | deterministischer Nachweis aller ACs, ohne Mocks |

## Implementation Details

Vorgehen TDD: zuerst der Python-Test (rot), dann Anpassung der Specs (gruen).

- Der Test liest Quell- und Spec-Dateien direkt; reine Dateiinhalt-Pruefungen sind mit `# doc-compliance-test` markiert (Abwesenheit toter Testids, Selektor-Wechsel, kein hart verdrahteter Pfad).
- Fuer „Testid existiert im Quellcode" werden alle `data-testid`-Vorkommen aus `frontend/src` gesammelt und gegen die in der Spec verwendeten statischen Testids abgeglichen.
- Der `__dirname`-Waechter geht ueber `frontend/e2e/**/*.ts` und `frontend/*.config.ts` und verlangt bei jeder `__dirname`-Nutzung eine Herleitung ueber `import.meta.url`.
- Der Listing-Nachweis ruft `npx playwright test --list` mit dem lokalen Config im Verzeichnis `frontend` auf (echter Prozess, ohne Netz, ohne Zugangsdaten) und prueft, dass die geaenderten Specs gelistet werden und kein Syntaxfehler auftritt.
- Autark: keine Schritte, die menschliches Eingreifen brauchen; keine Aenderung an Gate-Konfigurationen.

## Expected Behavior

- **Input:** Repository-Stand nach der Aenderung.
- **Output:** Unit-Test gruen; `npx playwright test --list` listet alle verbliebenen geaenderten Specs fehlerfrei.
- **Side effects:** keine; CI-Spec-Liste und Produktivcode bleiben unveraendert.

## Acceptance Criteria

- **AC-1:** Given die Spec `orts-vergleich-c1.spec.ts` prueft eine Seitenleiste „Meine Orte" und einen Knopf „Vergleichen" / When im Quellcode von `frontend/src` nach beiden UI-Elementen gesucht wird / Then gibt es keine Treffer und die Spec-Datei ist geloescht, sodass keine tote Browserpruefung mehr existiert.
  - Test: Python-Test prueft Abwesenheit der Datei und der beiden UI-Texte in `frontend/src` (# doc-compliance-test).

- **AC-2:** Given der Ortsformular-Gruppenwahl-Fall in `orts-gruppen-c2.spec.ts` / When der Selektor fuer das Gruppenfeld ausgewertet wird / Then verwendet er `#location-group`, das das Formular tatsaechlich rendert, und nicht mehr `input#group`.
  - Test: Python-Test prueft Selektor in der Spec und die Existenz der Id `location-group` in `LocationForm.svelte` (# doc-compliance-test).

- **AC-3:** Given `waypoints-editor.spec.ts` enthielt Faelle fuer Bestaetigen/Ablehnen und einen Speichern-Knopf, die in der Oberflaeche nicht existieren / When die Spec nach der Bereinigung gelesen wird / Then sind AC-6, AC-10 und AC-12 entfernt und keine Testids `waypoint-confirm`, `waypoint-reject` oder `waypoints-save-btn` werden mehr verwendet.
  - Test: Python-Test prueft Abwesenheit der Testids und der drei Faelle (# doc-compliance-test).

- **AC-4:** Given AC-11 in `waypoints-editor.spec.ts` hatte eine wirkungslose „nicht sichtbar"-Pruefung auf `waypoint-confirm-0` / When der Fall nach der Bereinigung laeuft / Then entfallen diese Zeile, waehrend die Pruefungen fuer Umbenennen und Loeschen eines Wegpunkts erhalten bleiben.
  - Test: Python-Test prueft, dass AC-11 vorhanden ist, keine confirm-Zeile enthaelt und rename-/delete-Pruefungen weiterhin enthaelt (# doc-compliance-test).

- **AC-5:** Given `trip-detail-overview-left.spec.ts` / When alle dort statisch verwendeten Testids mit den `data-testid`-Werten in `frontend/src` abgeglichen werden / Then existiert jede davon im Quellcode, insbesondere ist `trip-overview` in AC-15 ersetzt.
  - Test: Python-Test sammelt Testids aus Spec und Quellcode und vergleicht sie (# doc-compliance-test).

- **AC-6:** Given der Fall AC-6 in `feat-880-autosave-overlay.spec.ts` lief lokal gegen localhost mit Staging-Cookies / When die Spec den Login-Zustand laedt / Then liest sie den Pfad aus `test.info().project.use.storageState` des laufenden Projekts und enthaelt keinen fest verdrahteten Pfad `staging-880.json`.
  - Test: Python-Test prueft Vorhandensein von `project.use.storageState` und Abwesenheit von `staging-880.json` in der Spec (# doc-compliance-test).

- **AC-7:** Given `frontend/package.json` hat `"type": "module"` / When alle `.ts`-Dateien unter `frontend/e2e/` und alle `frontend/**/playwright*.config.ts` auf `__dirname` geprueft werden / Then leitet jede Datei, die `__dirname` nutzt, es ueber `fileURLToPath(import.meta.url)` her; Punkt 4 des Issues ist damit als „kein Handlungsbedarf" belegt.
  - Test: Python-Waechtertest ueber alle betroffenen Dateien (# doc-compliance-test).

- **AC-8:** Given die geaenderten Specs (`orts-gruppen-c2`, `waypoints-editor`, `trip-detail-overview-left`, `feat-880-autosave-overlay`) / When `npx playwright test --list` mit dem lokalen Config im Verzeichnis `frontend` laeuft / Then endet der Aufruf mit Exit 0, listet jede dieser Specs mit mindestens einem Fall und meldet keinen Syntaxfehler.
  - Test: `cd frontend && npx playwright test --list <die vier Specs>` als echter Prozess in Phase 6 (Ausgabe als Artefakt unter `docs/artifacts/feat-2942-playwright-nachlese/`); nicht Teil der Python-Kernschicht, weil der CI-Job `test` keine Node-Umgebung voraussetzt.

## Test Plan

Keine Mocks. Neuer Kern-Test `tests/unit/test_2942_playwright_nachlese.py` (deterministisch, ohne Netz, Muster `tests/unit/test_2243_playwright_loeschscheibe.py`), Dateiinhalt-Prüfungen markiert mit `# doc-compliance-test`.

| Testdatei | Art | Deckt |
|-----------|-----|-------|
| `tests/unit/test_2942_playwright_nachlese.py` (neu) | Kern, Dateisystem/Quellcode-Abgleich | AC-1 bis AC-7 |
| `npx playwright test --list` (lokale Config) | Prozesslauf in Phase 6, Artefakt | AC-8 |

**Mutations-Gegenprobe (Adversary):** orts-vergleich-c1 wiederhergestellt ⇒ AC-1 rot; `input#group` zurück ⇒ AC-2 rot; ein `waypoint-confirm`-Fall zurück ⇒ AC-3 rot; rename-Prüfung aus AC-11 entfernt ⇒ AC-4 rot; `trip-overview` zurück ⇒ AC-5 rot; harter `staging-880.json`-Pfad zurück ⇒ AC-6 rot; nacktes `__dirname` in eine e2e-Datei ⇒ AC-7 rot. Mutation nur per String-Ersetzung mit externer Sicherungskopie.

## Definition of Done

- Alle ACs erfüllt, `tests/unit/test_2942_playwright_nachlese.py` grün, vorher rot nachgewiesen.
- Bestehende Wächter `tests/unit/test_2243_playwright_loeschscheibe.py`, `tests/unit/test_3374_tote_browserpruefungen_geloescht.py`, `tests/unit/test_ts_repo_path_hardcoding.py` grün.
- `--list`-Nachweis (AC-8) als Artefakt abgelegt.
- Folge-Issue #3663 für Punkt 1 verlinkt; Issue #2942 mit Abschlusskommentar geschlossen.

## Known Limitations

- **Schnitt V3:** Dieses Ticket deckt nur die Punkte 2 bis 4 des Issues #2942 ab. Punkt 1 (Zusammenfuehrung der Scheiben-Configs 1895, 2213, 774, bundle-i, fix-1047, fix-1350, fix-1393) ist in das Folge-Issue **#3663** ausgelagert (Scheibe A: 1895/2213/1393/1350 inkl. Reparatur fix-1350; Scheibe B: 774/bundle-i/fix-1047 mit Kontofrage), weil die Konsolidierung nur mit Staging-Laeufen nachweisbar ist und das Scoping-Limit sprengt.
- Die geaenderten Specs werden lokal nur per `--list` nachgewiesen, nicht per Volllauf gegen Staging (Zugangsdaten noetig).
- `issue-943-activity-edit` und `issue-407-waypoint-editor-screen` sind bereits in #3207 geloescht; hier nichts zu tun.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Bereinigung von Testcode; keine Entscheidung ueber Kanaele, Provider, Datenmodell, Auth, Editor-Paradigma oder Test-/Deploy-Strategie.

## Changelog

- 2026-12-01: Initial spec created (Schnitt V3, Punkt 1 ausgelagert nach #3663)
