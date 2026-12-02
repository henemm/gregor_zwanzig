# Context: fix-3079-veraltete-compare-specs

## Request Summary
Issue #3079 (Nebenbefund aus /e2e-verify #3021): 7 Staging-Tests in
`frontend/e2e/fix-1350-compare-metric-select.staging.spec.ts` und
`frontend/e2e/compare-active-metrics-format.staging.spec.ts` sind rot, weil sie auf
`weather-metrics-vergleich-list|row-*|load-error` warten. Der Wetter-Reiter des Vergleichs
mountet diese Flächen seit #2794 S3a / #2913 nicht mehr. Ziel: veraltete Specs ersetzen oder
entfernen, abgesicherte Zusicherungen bleiben abgedeckt.

## Heutiger Wetter-Reiter (Ist)
- Komponente `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte`, Wurzel `wetter-tab` (data-context) :258
- Zeilen `wetter-zeile-{id}` (`MetrikZeile.svelte:62`), Entfernen `wetter-zeile-entfernen-{id}` :64
- Laden `wetter-tab-laden` :265, Fehler `wetter-tab-fehler` :270, Erneut laden `wetter-tab-erneut-laden` :276
- Vergleich lädt zusätzlich `/api/compare/metrics` (`compareMetricCatalogLoader.ts`), Fehler dort -> Fehlerzustand (`WetterTabInhalt.svelte:60-62`)
- Speichern: `wetterTabSpeicherung.ts`, nur 412-Pfad (neu laden, „Nochmal speichern") :173-176

## Abdeckungsabgleich der 7 alten Zusicherungen
| Alt | Nachfolger | Lauf |
|---|---|---|
| #1350 AC-1 Zeilen gruppiert | `s3a2794-teil3-zeilen.spec.ts:22` (AC-15, beide kinds); Unit `nicht_im_briefing_kontextkatalog.test.ts:55-84`, `compareMetricCatalogParity.test.ts:199,228` | Staging + CI-Unit |
| #1350 AC-3 Toggle, ein Save, persistiert | `hub-wetter-metriken-speichert-selbst.spec.ts:220` MS-1, :479 MS-6, :283 MS-3; Unit `f003_vergleich_speicherer_hub_schlange.test.ts:183`, `fixloop3_c2_altformat_active_metrics.test.ts:166` | CI |
| #1350 AC-5 Öffnen ohne PUT | `hub-editor-autosave-gesten-gate.spec.ts:180` GG-1; `hub-wetter-metriken-speichert-selbst.spec.ts:228`; Unit `signatur_stabil_2988.test.ts:19` | CI |
| #1350 AC-4 Fehler + Wiederholen | `s3a2794-teil3-laden.spec.ts:50` (Staging); Unit `fixloop4_vergleich_katalog_ladefehler.test.ts:53/68`, `wetter_laden_fehler_2988.test.ts:32-34` | CI-Unit + Staging |
| #1373 Häkchen/kein Schreiben ohne Änderung/genau einmal | MS-1 :229; Unit `signatur_stabil_2988.test.ts:28-33`, `vergleich_412_aufloesung_2988.test.ts:572-575` | CI |
| #1373 Rücksetzpfad nach Fehlspeichern | nicht abgedeckt; heutiges Paradigma: Auto-Save mit Speicher-Chip/„Nochmal speichern" (`hub-save-chip.spec.ts:302` SC-4 für andere Fläche) | — |
| #1373 verzögerter Katalog + Reiterwechsel | nicht abgedeckt; nächstliegend `s3a2794-teil3-laden.spec.ts:21`, Unit `wetter_laden_fehler_2988.test.ts:73` | — |

## Betroffene Dateien (Entfernen-Kandidaten)
- `frontend/e2e/fix-1350-compare-metric-select.staging.spec.ts`
- `frontend/e2e/compare-active-metrics-format.staging.spec.ts`
- `frontend/e2e/compare-active-metrics-format.staging.setup.ts`
- `frontend/playwright.compare-active-metrics-format.staging.config.ts`
- `frontend/e2e/playwright.fix-1350.staging.config.ts` (bereits defekt: storageState `staging-1332.json` wird nicht mehr erzeugt, `docs/context/feat-2942-playwright-nachlese.md:22`)

## Dependents
- Kommentare: `frontend/src/lib/components/compare/__tests__/compareActiveMetricsStorageFormat.test.ts:296-303` (nennt Staging-Spec als Rücksetz-Nachweis), `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/compareMetricSelection.test.ts:6`
- Historische Doku (docs/context, docs/specs) — Altbelege, nicht anpassen
- Nicht in `.github/ci_e2e_specs.txt`, `E2E_MIN_SPECS`, Hooks, settings
- `test_e2e_positivliste_ratschen_bindung.py`: zählt `../`-Schreibpfade im Korpus (>=23) — vor Löschung prüfen, ob die Specs solche Pfade enthalten

## Risiken
- Zählratsche Schreibpfade (s.o.)
- Lücken 6/7 nicht still verlieren: entweder Nachfolge-Test oder begründet als obsolet (Paradigmenwechsel) dokumentieren

## Messung Schreibpfad-Ratsche (2026-12-01)
`_schreibpfade()` liefert 23 korrekte `../`-Pfade; 3 davon in `fix-1350-compare-metric-select.staging.spec.ts`
(:103,:189,:284). Löschung -> 20; `test_filter_c_kriterium_ist_geeicht` (`assert len(korrekt) >= 23`,
`tests/unit/test_e2e_positivliste_ratschen_bindung.py:~194`) muss mit Nachmess-Vermerk auf 20 gesenkt werden
(Präzedenz: 2026-11-12, fix-1350t3).

## Analysis

**Type:** Bugfix (Test-Infrastruktur, kein Produktcode)

### Affected Files
| Datei | Change |
|---|---|
| `frontend/e2e/fix-1350-compare-metric-select.staging.spec.ts` | DELETE |
| `frontend/e2e/compare-active-metrics-format.staging.spec.ts` | DELETE |
| `frontend/e2e/compare-active-metrics-format.staging.setup.ts` | DELETE |
| `frontend/playwright.compare-active-metrics-format.staging.config.ts` | DELETE |
| `frontend/e2e/playwright.fix-1350.staging.config.ts` | DELETE (bereits defekt) |
| `frontend/e2e/hub-wetter-metriken-speichert-selbst.spec.ts` (CI-Liste) | MODIFY: +MS-8, +MS-9 je kind |
| `tests/unit/test_e2e_positivliste_ratschen_bindung.py` | MODIFY: Schwelle 23 -> 20 + Nachmess-Vermerk 2026-12-01 |
| `frontend/src/lib/components/compare/__tests__/compareActiveMetricsStorageFormat.test.ts` | MODIFY Kommentar :296-303 (Nachweis abgelöst, nicht nur Dateiname streichen) |
| `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/compareMetricSelection.test.ts` | MODIFY Kommentar :6 |

### Scope / Risk
~ +100 LoC Tests, ~ -700 LoC gelöschte Alt-Specs; Risiko niedrig (keine Produktdatei, keine CI-Liste/`E2E_MIN_SPECS` betroffen, da MS-8/9 in bestehender CI-Datei).

### Technical Approach (Variante B, Plan-Agent bestätigt)
- **MS-8 (je kind):** `GET /api/metrics` (vergleich zusätzlich `/api/compare/metrics`) per `page.route` zurückhalten, Reiter Wetter öffnen, im Wartefenster zu Zustellung und zurück, freigeben; Zusicherung: geseedete Metrik-Zeile sichtbar, 0 PUTs über ein Stabilitätsfenster (`bleibtBei`), Server-Auswahl == Seed. Fängt: Flush-Guard/Remount sendet während der Ladephase einen leeren/halbfertigen Stand.
- **MS-9 (je kind):** PUT auf die Ressource (Trip: erste Ressource des Vorgangs) mit 500 scheitern lassen, Metrik per „−" entfernen; Zusicherung: Chip `data-state=error`, Zeile bleibt so, wie der Nutzer sie gesetzt hat (kein Rollback — heutiges Auto-Save-Paradigma), Server-Stand unverändert; nach Aufheben der Störung sendet die nächste Änderung den vollständigen Stand (beide Änderungen gespeichert).
- Ablösung des alten #1373-„Rücksetzpfads": approved Spec `feat_2794_s3a_teil3_wetter.md` fordert keinen Rollback; Fehler ist über den Speicher-Chip sichtbar, MS-9 hält das fest.
- Reihenfolge: Ratsche + Kommentare, dann Tests, Löschen zuletzt; danach grep auf Restverweise.

### Dependencies
Helfer `seedHub`, `HUB_KINDS`, `hubApiPath` (`frontend/e2e/helpers`), `WT`, `oeffneWetter` (`s3a2794-teil3.helpers.ts`); Muster `s3a2794-teil3-laden.spec.ts:21`, `hub-save-chip.spec.ts:60` (scheiternPuts).

### Open Questions
keine (kein Produkt-Zielkonflikt: Verhalten nach Fehlspeichern folgt der freigegebenen #2794-Spec)
