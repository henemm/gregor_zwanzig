---
entity_id: fix_3079_veraltete_compare_specs
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-3079-veraltete-compare-specs
tags: [test-infrastruktur, e2e, playwright, vergleich]
---

# Veraltete Staging-Specs des Vergleichs (#1350/#1373) ersetzen (Issue #3079)

## Approval

- [ ] Approved

## Purpose

Zwei Staging-Playwright-Specs (#1350, #1373) warten auf Oberflächen des Vergleichs-Wetter-Reiters (`weather-metrics-vergleich-list`, `row-*`, `load-error`), die es seit dem Umbau #2794 S3a / #2913 nicht mehr gibt; sieben Tests sind dadurch dauerhaft rot und beweisen nichts mehr. Die Specs werden entfernt, ihre Zusicherungen gegen heutige Tests abgeglichen, und die zwei echten Lücken werden mit neuen CI-Tests im bestehenden Hub-Spec geschlossen. Reiner Test-Umbau, kein Produktcode.

## Source

- **File:** `frontend/e2e/hub-wetter-metriken-speichert-selbst.spec.ts`
- **Identifier:** neue Tests MS-8 und MS-9 (je Hub-Art aus `HUB_KINDS`: Trip und Vergleich)

> **Schicht-Hinweis:** Betroffen ist ausschließlich die Test-Schicht des Frontends (`frontend/e2e/`, `frontend/src/**/__tests__/`) sowie ein Python-Ratschentest unter `tests/unit/`. Keine Datei unter `frontend/src/` außerhalb von `__tests__`, kein Go-/Python-Produktcode.
>
> **Trip/Ortsvergleich-Teilung:** Die neuen Tests laufen für beide Arten (`HUB_KINDS`), keine einseitige Neuanlage.
> **Mandantentrennung / Kanäle:** nicht berührt (keine Nutzerdaten-Logik, kein Briefing-Inhalt geändert).

## Estimated Scope

- **LoC:** ca. +120 (Tests), ca. -750 (gelöschte Alt-Specs)
- **Files:** 9 (5 löschen, 4 ändern)
- **Effort:** low-medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/e2e/helpers` (`seedHub`, `HUB_KINDS`, `hubApiPath`) | Test-Helfer | Hub je Art anlegen, Ressourcenpfad bestimmen |
| `frontend/e2e/s3a2794-teil3.helpers.ts` (`WT`, `oeffneWetter`) | Test-Helfer | Selektoren und Öffnen des Wetter-Reiters |
| `frontend/e2e/s3a2794-teil3-laden.spec.ts:21` | Muster | Katalog per `page.route` zurückhalten |
| `frontend/e2e/hub-save-chip.spec.ts:60` | Muster | PUT scheitern lassen (`scheiternPuts`) |
| `docs/specs/modules/feat_2794_s3a_teil3_wetter.md` (approved) | Spec | Auto-Save-Paradigma, kein Rollback |
| `.github/ci_e2e_specs.txt`, `E2E_MIN_SPECS` | CI-Konfiguration | bleiben unverändert (Zieldatei ist bereits gelistet) |
| `tests/unit/test_e2e_positivliste_ratschen_bindung.py` | Ratschentest | Schwelle der `../`-Schreibpfade |

## Scope

### Affected Files

| Datei | Änderung | Beschreibung |
|---|---|---|
| `frontend/e2e/fix-1350-compare-metric-select.staging.spec.ts` | DELETE | veraltete #1350-Spec |
| `frontend/e2e/compare-active-metrics-format.staging.spec.ts` | DELETE | veraltete #1373-Spec |
| `frontend/e2e/compare-active-metrics-format.staging.setup.ts` | DELETE | Setup nur für #1373-Spec |
| `frontend/playwright.compare-active-metrics-format.staging.config.ts` | DELETE | Config nur für #1373-Spec |
| `frontend/e2e/playwright.fix-1350.staging.config.ts` | DELETE | Config bereits defekt (storageState `staging-1332.json` wird nicht mehr erzeugt) |
| `frontend/e2e/hub-wetter-metriken-speichert-selbst.spec.ts` | MODIFY | +MS-8, +MS-9 je Art |
| `tests/unit/test_e2e_positivliste_ratschen_bindung.py` | MODIFY | Schwelle 23 auf 20, Nachmess-Vermerk 2026-12-01 |
| `frontend/src/lib/components/compare/__tests__/compareActiveMetricsStorageFormat.test.ts` | MODIFY | Kommentar Z. 296-303 ehrlich korrigieren |
| `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/compareMetricSelection.test.ts` | MODIFY | Kommentar Z. 6 ehrlich korrigieren |

## Implementation Details

Reihenfolge: (1) Ratsche und Kommentare, (2) neue Tests MS-8/MS-9, (3) Löschen, (4) Restverweis-Suche (`grep`) über das Repo.

**Abdeckungsabgleich der 7 alten Zusicherungen**

| Alt | Nachfolger / Status | Lauf |
|---|---|---|
| #1350 AC-1 Zeilen gruppiert | `s3a2794-teil3-zeilen.spec.ts:22` (AC-15, beide Arten); Unit `nicht_im_briefing_kontextkatalog.test.ts:55-84`, `compareMetricCatalogParity.test.ts:199,228` | Staging + CI-Unit |
| #1350 AC-3 Toggle, ein Save, persistiert | `hub-wetter-metriken-speichert-selbst.spec.ts` MS-1 (:236), MS-6 (:495), MS-3 (:299); Unit `f003_vergleich_speicherer_hub_schlange.test.ts:183`, `fixloop3_c2_altformat_active_metrics.test.ts:166` | CI |
| #1350 AC-5 Öffnen ohne PUT | `hub-editor-autosave-gesten-gate.spec.ts:180` (GG-1); `hub-wetter-metriken-speichert-selbst.spec.ts:243` (MS-1-Vorbedingung); Unit `signatur_stabil_2988.test.ts:19` | CI |
| #1350 AC-4 Fehler + Wiederholen | `s3a2794-teil3-laden.spec.ts:50` (Staging); Unit `fixloop4_vergleich_katalog_ladefehler.test.ts:53/68`, `wetter_laden_fehler_2988.test.ts:32-34` | CI-Unit + Staging |
| #1373 Häkchen / kein Schreiben ohne Änderung / genau einmal | MS-1 (:243); Unit `signatur_stabil_2988.test.ts:28-33`, `vergleich_412_aufloesung_2988.test.ts:572-575` | CI |
| #1373 Rücksetzpfad nach Fehlspeichern | **abgelöst** (Paradigmenwechsel: Auto-Save mit Speicher-Chip, kein Rollback). Neuer Nachweis des heutigen Verhaltens: MS-9 | CI |
| #1373 verzögerter Katalog + Reiterwechsel | vorher nicht abgedeckt, neu: MS-8 (Unit-Nachbar `wetter_laden_fehler_2988.test.ts:73`) | CI |

**MS-8 (je Art):** `GET /api/metrics` (Vergleich zusätzlich `/api/compare/metrics`) per `page.route` zurückhalten, Wetter-Reiter öffnen, im Wartefenster zu Zustellung und zurück zu Wetter wechseln, Katalog freigeben. Geprüft: geseedete Metrik-Zeile sichtbar, über ein Stabilitätsfenster (`bleibtBei`) 0 PUTs, Server-Auswahl gleich Seed.

**MS-9 (je Art):** PUT auf die Ressource (`hubApiPath`) mit 500 scheitern lassen, Nutzer entfernt eine Metrik per „−". Geprüft: Speicher-Chip `data-state=error`, Zeile bleibt, wie der Nutzer sie gesetzt hat (kein Rollback, siehe `feat_2794_s3a_teil3_wetter.md`), Server-Stand unverändert. Nach Aufheben der Störung speichert die nächste Änderung den vollständigen Stand (beide Änderungen).

**Ratsche:** `test_filter_c_kriterium_ist_geeicht`: `assert len(korrekt) >= 23` wird `>= 20`, in Assert-Kommentar und Docstring mit Nachmess-Vermerk 2026-12-01 (3 der 23 `../`-Schreibpfade lagen in der gelöschten #1350-Spec, Präzedenz 2026-11-12 fix-1350t3).

**Kommentare:** `compareActiveMetricsStorageFormat.test.ts:296-303` und `compareMetricSelection.test.ts:6` nennen die Staging-Spec als Rücksetz-Nachweis; der Text sagt künftig ehrlich, dass dieser Nachweis abgelöst bzw. entfernt ist (nicht nur Dateiname streichen).

## Test Plan

### Automated Tests (TDD RED)

- [ ] MS-8 Trip: GIVEN Trip mit geseedeter Metrik und zurückgehaltenem Katalog / WHEN Wetter -> Zustellung -> Wetter, Katalog frei / THEN Zeile sichtbar, 0 PUTs, Server == Seed
- [ ] MS-8 Vergleich: wie oben, mit zusätzlich zurückgehaltenem `/api/compare/metrics`
- [ ] MS-9 Trip: GIVEN PUT liefert 500 / WHEN Metrik per „−" entfernt / THEN Chip `error`, Zeile bleibt weg, Server unverändert; nach Störungsende speichert nächste Änderung beide Änderungen
- [ ] MS-9 Vergleich: wie oben
- [ ] Ratsche: `uv run pytest tests/unit/test_e2e_positivliste_ratschen_bindung.py` grün mit Schwelle 20 (zählt nach Löschung genau 20 korrekte Pfade)

**Ehrliche RED-Erwartung:** MS-8/MS-9 sind Charakterisierungstests des heutigen, korrekten Verhaltens und können sofort grün sein; ein echtes RED gibt es nicht. Ihre Beißkraft wird in der Adversary-Phase per Mutation nachgewiesen (z. B. Flush-Guard sendet während der Ladephase; Rollback bei Fehler ergänzt) und muss je Mutation rot werden. Die Ratsche ist heute mit 23 grün; erst die Löschung senkt die Zählung auf 20, daher Schwelle zusammen mit der Löschung senken.

## Acceptance Criteria

- **AC-1:** Given die zwei veralteten Staging-Specs (#1350, #1373) samt Setup und beiden Playwright-Configs / When die Bereinigung abgeschlossen ist / Then sind alle fünf Dateien entfernt und außerhalb der historischen Ablagen `docs/context` und `docs/specs` verweist nichts mehr auf sie
  - Test: Repo-Suche nach den fünf Dateinamen ergibt außerhalb `docs/context`/`docs/specs` keinen Treffer; kein CI-Lauf und keine Liste referenziert sie

- **AC-2:** Given die sieben Zusicherungen der alten Specs / When der Abdeckungsabgleich in dieser Spec geprüft wird / Then ist jede Zusicherung entweder einem heute laufenden Test zugeordnet oder ausdrücklich als abgelöst begründet
  - Test: Abgleichstabelle dieser Spec nennt für alle sieben Zeilen einen existierenden Nachfolgetest (CI oder Staging) bzw. den Vermerk „abgelöst"

- **AC-3:** Given ein Trip bzw. ein Ortsvergleich mit gespeicherter Metrik-Auswahl, dessen Metrik-Katalog verzögert antwortet / When der Nutzer den Wetter-Reiter öffnet, während des Wartens zu Zustellung und zurück zu Wetter wechselt und der Katalog dann eintrifft / Then zeigt der Reiter die gespeicherte Metrik-Zeile, es wird nichts gespeichert (0 PUTs über ein Stabilitätsfenster) und die Auswahl auf dem Server bleibt unverändert
  - Test: MS-8 in `hub-wetter-metriken-speichert-selbst.spec.ts` für beide Arten; beim Vergleich ist zusätzlich `/api/compare/metrics` zurückgehalten

- **AC-4:** Given ein Trip bzw. ein Ortsvergleich, dessen Speichern (PUT) mit Fehler 500 scheitert / When der Nutzer im Wetter-Reiter eine Metrik per „−" entfernt / Then zeigt der Speicher-Chip den Fehlerzustand, die Zeile bleibt so, wie der Nutzer sie gesetzt hat (kein automatisches Zurücksetzen), der Server-Stand bleibt unverändert, und nach Behebung der Störung speichert die nächste Änderung den vollständigen Stand mit beiden Änderungen
  - Test: MS-9 in `hub-wetter-metriken-speichert-selbst.spec.ts` für beide Arten

- **AC-5:** Given die Schreibpfad-Zählratsche mit Schwelle 23, von der drei Pfade in der gelöschten #1350-Spec lagen / When die Spec entfernt und die Schwelle mit Nachmess-Vermerk vom 2026-12-01 (Assert und Docstring) auf 20 gesenkt wird / Then besteht `test_filter_c_kriterium_ist_geeicht` und zählt genau 20 korrekte Pfade
  - Test: `uv run pytest tests/unit/test_e2e_positivliste_ratschen_bindung.py` grün

- **AC-6:** Given die zwei Unit-Test-Kommentare, die die gelöschte Staging-Spec als Rücksetz-Nachweis nennen / When sie überarbeitet werden / Then steht dort ehrlich, dass dieser Nachweis abgelöst bzw. entfernt ist, und es bleibt kein Verweis auf eine nicht mehr existierende Datei
  - Test: Beide Unit-Dateien laufen weiterhin grün (Vitest); Kommentartext benennt die Ablösung (Review-Punkt, kein Verhaltensnachweis)

- **AC-7:** Given die CI-Liste der E2E-Specs und `E2E_MIN_SPECS` / When MS-8 und MS-9 in der bereits gelisteten Datei ergänzt werden / Then bleiben beide unverändert und der CI-Lauf `e2e` führt die neuen Tests mit aus
  - Test: `.github/ci_e2e_specs.txt` und `E2E_MIN_SPECS` ohne Diff; CI-Check `e2e` grün

## Definition of Done

- [ ] Spec freigegeben (`approved`/`freigabe`)
- [ ] AC-1 bis AC-7 durch die genannten Tests bzw. grep-Prüfung nachgewiesen; MS-8/MS-9 je kind grün im CI-Stack
- [ ] Mutations-Gegenprobe: Flush/PUT während der Ladephase färbt MS-8 rot, Rollback bei Fehlspeichern färbt MS-9 rot
- [ ] Ratsche `test_e2e_positivliste_ratschen_bindung.py` grün mit Schwelle 20
- [ ] PR mit allen 6 CI-Checks grün, Merge, Deploy, Selftest Exit 0

## Known Limitations

- MS-8/MS-9 sind Charakterisierungstests und können ohne Produktänderung sofort grün sein; ihre Wirksamkeit hängt am Mutationsnachweis der Adversary-Phase.
- Der Rücksetzpfad nach Fehlspeichern des alten #1373-Paradigmas wird bewusst nicht wiederhergestellt (abgelöst durch Auto-Save mit Speicher-Chip).
- Historische Verweise in `docs/context` und `docs/specs` bleiben unverändert (Altbelege).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reiner Test-Aufräumschritt; das Verhalten folgt der freigegebenen Spec `feat_2794_s3a_teil3_wetter.md`, keine neue Entscheidungsfläche.

## Changelog

- 2026-12-01: Initial spec created (Issue #3079)
- 2026-12-01: Zeilenangaben der Abgleichstabelle nachgezogen (Adversary F-A1)
