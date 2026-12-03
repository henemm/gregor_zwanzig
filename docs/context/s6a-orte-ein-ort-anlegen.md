# Kontext: s6a-orte-ein-ort-anlegen (#3587, Teil von #2798 S6, Epic #2791)

## Request Summary
Ein Orte-Abo darf genau einen Ort haben (ADR-0107 Nr. 1, PO-Entscheidung #2798 Umfang 2: „Anlegen mit einem Ort möglich“). Der Anlege-Assistent verlangt aber noch zwei Orte; außerdem steht in Status-Zeile und Startseite „1 Orte“ (ADR-0124 Nr. 10: kein Text setzt mehrere Orte voraus). Server (Go `validateComparePreset`, Python) und Hub kennen keine Untergrenze 2 – nur der Assistent.

## Related Files (Explore 30.11., main 43431e2)
- `frontend/src/lib/components/compare-new/CompareNewEditor.svelte`: `orteOk = pickedIds.length >= 2` (Z. 285 → `metrikenFrei` 288, `done` 303, `pflichtErfuellt` 319), `orteContinueReady >= 2` (325; Desktop-Hinweis `vergleich.neu.min_orte` + Weiter-Knopf 550–551), mobil `restOrte = 2 - n` mit `$tn('vergleich.neu.noch_orte', restOrte)` (641–642).
- `frontend/src/lib/components/compare/steps/Step2Orte.svelte`: Zähler `counterText` (88–93, `n < 2` → `vergleich.orte.min_erforderlich`), `counterColor` (95–97), `denseCounterText` (101–107, `vergleich.orte.min_kurz`).
- `frontend/src/lib/components/shared/subscriptionTabs.ts:75`: Sperrhinweis Reiter Wetter `vergleich.anlegen.sperre_wetter` („erst mind. 2 Orte auswählen“).
- Kataloge `frontend/src/lib/i18n/messages/{de,en}/vergleich.json`: `anlegen.sperre_wetter` (4), `orte.min_erforderlich` (45), `orte.min_kurz`, `neu.min_orte` (114), `neu.noch_orte.one/.other` (118–119).
- „1 Orte“: `bausteine.vergleich.orte_anzahl` („{anzahl} Orte“, ohne Einzahl) in `molecules/CompareStatusRow.svelte:53` und `routes/_home/cockpitHelpers.ts:282`. Richtiges Muster: `listen.anzahl.orte` (`.one`/`.other`, `$tn`/`trn`), genutzt in `compare/subscriptionHelpers.ts:176` und `routes/compare/[id]/+page.svelte:202`.

## Existing Patterns
Freischaltung über `anlegeLockEngine` (`tailUnlocked`, `canFinish`, `canFinishMitStandardwerten`) mit Booleans; die Ortszahl-Regel steht nur im Aufrufer. Mehrzahl über `$tn(key, count)`.

## Tests, die die Regel 2 heute festschreiben (anzupassen)
`compare/__tests__/step2_orte_library_grouping.test.ts:115`, `step2_orte_pickedids_prop.test.ts:58`, `vergleich_hub_sprache.test.ts:101/260/331`, `compare_layout_tab_dissolution.test.ts:69`, `compare-new/__tests__/compareNewVorlage.test.ts:231–251`, `compare_anlege_freischaltung.test.ts:42/56`, `shared/__tests__/compare_new_editor_mobil_orte_schritt.test.ts:187–205`, Katalog-Anker `compare/__tests__/f10KatalogAnker.ts:81/84/157`, `trip-detail/__tests__/f9KatalogAnker.ts:65`; Staging-/E2E-Specs `e2e/compare-flow-navigation.spec.ts:93–111`, `compare-editor-slice3.spec.ts:131–142`, `compare-editor-fidelity-s8d.spec.ts:87/222/233`.

## Dependencies
Keine Server-Änderung; Mockup/Elementliste nennen schon „Schon ein einzelner Ort ergibt ein vollständiges Briefing“ (Hub). Mail/Telegram/SMS/Premium-SMS für einen Ort: geliefert in #3122 (AC-36).

## Risks
- Viele Bestands-Tests schreiben „mindestens 2“ fest; sie müssen sinngemäß auf 1 umgestellt werden, nicht gelöscht.
- Elementlisten-Abgleich: neue Zählertexte müssen zur Elementliste passen, falls dort „min. 2“ steht (Explore: kein Treffer).

## Analysis

**Type:** Feature (Frontend, Laufzeitcode).

**Affected Files**
| Datei | Change |
|---|---|
| `compare-new/CompareNewEditor.svelte` | MODIFY: Untergrenze 2 → 1 (`orteOk`, `orteContinueReady`, `restOrte`) |
| `compare/steps/Step2Orte.svelte` | MODIFY: Zähler-Schwelle 2 → 1 |
| `i18n/messages/{de,en}/vergleich.json` | MODIFY: `anlegen.sperre_wetter`, `orte.min_erforderlich`, `orte.min_kurz`, `neu.min_orte` ohne „2“ |
| `molecules/CompareStatusRow.svelte`, `routes/_home/cockpitHelpers.ts` | MODIFY: `listen.anzahl.orte` mit Mehrzahl statt `bausteine.vergleich.orte_anzahl` |
| `i18n/messages/{de,en}/bausteine.json` | MODIFY: ungenutzten Schlüssel `bausteine.vergleich.orte_anzahl` entfernen |
| Bestands-Tests (Liste oben) | MODIFY: Regel 1 statt 2 |
| neuer Test `compare-new/__tests__/anlegen_ein_ort_3587.test.ts` | CREATE |

**Scope/Risk:** ca. 20 LoC Produktiv + Katalog, ca. 15 Testdateien angepasst. Risiko niedrig–mittel (viele Testanker), keine Datenmodell-/Server-Änderung, kein Mail-Pfad.

**Technical Approach:** Eine Konstante `MIN_ORTE = 1` im Editor (bzw. in `Step2Orte`), überall statt der Zahl 2. Texte: DE „erst einen Ort auswählen“ / „min. 1 erforderlich“ / „min. 1“ / „mind. einen Ort auswählen“; EN „select a location first“ / „min. 1 required“ / „min. 1“ / „select at least one location“. Upper-Hinweis „viel — Empfehlung 3–5“ bleibt (kein Ranking, nur Lesbarkeit der Übersicht). Mobil „noch 1 Ort nötig“ erscheint nur noch bei 0 Orten.

**Open Questions:** keine Produktfrage; Texte folgen ADR-0107/ADR-0124 Nr. 10.
