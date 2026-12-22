---
entity_id: fix_3774_risiko_eine_quelle
type: refactor
created: 2026-12-05
updated: 2026-12-05
status: draft
supersedes: []
version: "1.0"
workflow: fix-3774-orange-pille
tags: [etappen-pille, frontend, aufraeumen, ampel, issue-3774, issue-3260]
---

# Etappen-Risiko: eine Abbildung Risiko zu Pille, tote Parallel-Abbildungen entfernen (Issue #3774)

## Approval

- [ ] Approved

Freigabe: PO-Freigabe 2026-11-21 zu Issue #3260 (Auftrag „Alles, ohne Rückfrage“) bzw. grüne Briefing-Ampel im Auto-Modus (ADR-0135). Status bleibt `draft`, bis der Workflow die Freigabe setzt.

## Purpose

Issue #3774 meldet, die vierte Ampelstufe `orange` („Kritisch“) erscheine an vier Frontend-Stellen neutral. Die Nachprüfung zeigt: Nutzer sehen heute keinen Fehler. Alle sichtbaren Etappen-Pillen (Hub-Übersicht `TripStageRow`, mobile Karte und Editor `StageCardM`) laufen bereits über `riskToPill` in `frontend/src/lib/utils/stageRisk.ts` mit vier Stufen (#3260 S3b1). Die im Issue genannten Stellen sind toter Code, den keine Route einbindet. Ziel ist, diese Parallel-Abbildungen zu löschen, damit es genau eine Abbildung Risiko zu Pille gibt (#3260 E5, „ein Katalog, eine Verarbeitung“) und `orange` bei einer späteren Wiederverwendung nicht still verschluckt wird.

## Source

- **File:** `frontend/src/lib/utils/stageRisk.ts` (bleibt die einzige Quelle, unverändert)
- **Identifier:** `function riskToPill`, `type StageRisk`
- **Zu entfernen:** `riskTone` und `RiskPillTone` in `frontend/src/routes/_home/cockpitHelpers.ts`; `StageList.svelte` und `StageDetailRow.svelte` in `frontend/src/lib/components/trip-detail/`

Schicht: nur Frontend (SvelteKit). Go-API und Python-Core bleiben unberührt.

## Estimated Scope

- **LoC:** ca. -370 (fast nur Löschung), Test ca. +60
- **Files:** 2 Löschungen (Komponenten), ca. 7 angepasste Dateien, 1 neue Testdatei
- **Effort:** low bis medium (Risiko liegt in Prüfstand, Wächter-Listen und Katalog)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/routes/_home/cockpitHelpers.ts` | MODIFY | `RiskPillTone` und `riskTone()` (ca. Z. 95-103) löschen; dadurch ungenutzten Import `StageWeatherResult` entfernen, falls verwaist. |
| `frontend/src/lib/components/trip-detail/StageList.svelte` | DELETE | Nicht gemountet, eigener Abruf `/stages/weather`. |
| `frontend/src/lib/components/trip-detail/StageDetailRow.svelte` | DELETE | Nur über `StageList` erreichbar, eigenes Mapping mit drei Stufen. |
| `frontend/src/lib/components/trip-detail/index.ts` | MODIFY | Beide Exporte entfernen. |
| `frontend/src/lib/components/trip-detail/__tests__/f9Pruefstand.ts` | MODIFY | `K.StageList`, `K.StageDetailRow` und die Aufrufe in `etappenRendern()` entfernen. |
| `frontend/src/lib/components/trip-detail/__tests__/f9KatalogAnker.ts` | MODIFY | Anker verwaister Schlüssel entfernen, Kommentar (ca. Z. 125) anpassen. |
| `frontend/src/lib/__tests__/bausteine_waechter_regeln.ts` | MODIFY | Die zwei Listeneinträge `StageDetailRow` und `StageList` (ca. Z. 596-597) entfernen; `StagePill` bleibt. |
| `frontend/src/lib/i18n/messages/de/trip.json`, `frontend/src/lib/i18n/messages/en/trip.json` | MODIFY | Verwaiste Schlüssel parallel entfernen: sicher `trip.risiko.gering`, `trip.risiko.mittel`, `trip.risiko.hoch`, `trip.etappe.hm`, `trip.etappe.wind`; `trip.etappe.max_hoehe` und `trip.etappe.segmente` nach Prüfung. Maßgeblich ist `frontend/src/lib/i18n/__tests__/katalog_schluessel_haben_verwender.test.ts`. |
| Referenz-Snapshots von `etappenRendern()` (falls vorhanden) | MODIFY | Nachziehen, soweit sie die gelöschten Komponenten enthielten. |
| `frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts` | CREATE | Wächter: keine zweite Abbildung Risiko zu Pille; Löschungen belegt. |

Nicht verwaist, bleiben: `trip.etappe.distanz`, `trip.etappe.aufstieg`, `trip.etappe.abstieg`, `trip.wegpunkte`, `trip.hub.keine_etappen`.

### Nicht-Ziele

- `frontend/src/lib/components/molecules/StagePill.svelte` bleibt unverändert. Es ist das Schaufenster-Molekül des Design-Systems (`routes/_design-system/+page.svelte`) mit eigenem Modell `high|med|low`, nicht der Risiko-Enum `green|yellow|orange|red` einer Etappe.
- `riskToPill`, `Pill.svelte`, `app.css`, Tokens und Katalog `bausteine.risiko.*` bleiben unverändert.
- Kein Backend, keine Kanäle (Mail, Telegram, SMS, Premium-SMS nicht betroffen), keine Nutzerdaten.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/lib/utils/stageRisk.ts` (`riskToPill`) | Modul | einzige Abbildung Risiko zu Pille; Referenz des Wächters |
| `frontend/src/lib/components/trip-detail/__tests__/etappen_pille_vier_stufen_3260.test.ts` | Test | belegt `orange` zu „Kritisch“ in `TripStageRow` und `StageCardM`, muss grün bleiben |
| `frontend/src/lib/i18n/__tests__/katalog_schluessel_haben_verwender.test.ts` | Test | bestimmt, welche Schlüssel verwaist sind |
| `frontend/src/lib/__tests__/bausteine_waechter_regeln.ts` | Test-Regeln | Listen mit Komponentennamen |
| Spec `feat_3260_s3b1_etappen_pille_vier_stufen`, `feat_3260_s3b2_pille_abo_ampel` | Spec | Vorgänger, setzen die vier Stufen um |
| ADR-0127 (Ein Katalog, eine Verarbeitung) | ADR | Leitlinie |

## Implementation Details

Variante C (Tech-Lead-Entscheid, Kontextdatei `docs/context/fix-3774-orange-pille.md`): Löschen statt Umbauen. Variante A (nur `orange` ergänzen) ließe drei Wortschätze am Leben, Variante B (`StageDetailRow` auf `riskToPill` umstellen) bräuchte einen Test für eine nie gerenderte Komponente. Ein Folge-Issue nur zum Löschen widerspräche der PO-Vorgabe, Epics themenweise abzuschließen.

Ablauf: Zuerst den Wächtertest schreiben und rot sehen (heute existieren `riskTone`, `StageList`, `StageDetailRow` und eine zweite Abbildung). Dann löschen, Exporte, Prüfstand, Anker und Wächter-Listen nachziehen, danach verwaiste Schlüssel aus beiden Katalogen entfernen (DE und EN gleichzeitig). Der Wächter prüft per Dateisystem über `frontend/src` (ohne Tests, ohne `stageRisk.ts`, ohne `StagePill.svelte`), dass keine Datei den Risiko-Enum selbst auf einen Pillen-Ton oder ein Pillen-Wort abbildet (Fund: Zuordnung der Werte `green`/`yellow`/`orange`/`red` zu `good`/`warn`/`bad`-Tönen oder zu Risiko-Wörtern).

## Expected Behavior

- **Input:** `risk` einer Etappe: `green`, `yellow`, `orange`, `red` oder fehlend.
- **Output:** Unverändert. Hub-Übersicht und mobile Karte zeigen OK, Achten, Kritisch (orange), Risiko und „—“ über `riskToPill`.
- **Side effects:** Keine sichtbare Änderung. Weniger Code, kleinerer Katalog.

## Test Plan

### Automated Tests (TDD RED)

Läufer ist `node --test` (kein Vitest); Komponenten per SSR (`svelte/server`); keine Mocks, Nachweis an realen Modulen und am Dateisystem.

- [ ] GIVEN `cockpitHelpers.ts` WHEN das echte Modul importiert wird THEN gibt es keinen Export `riskTone` (rot vor der Änderung).
- [ ] GIVEN das Verzeichnis `trip-detail/` WHEN es gelesen wird THEN fehlen `StageList.svelte` und `StageDetailRow.svelte`, und kein Quelltext unter `frontend/src` referenziert beide Namen (rot vor der Änderung).
- [ ] GIVEN alle Quelldateien unter `frontend/src` außer `stageRisk.ts`, `StagePill.svelte` und Tests WHEN nach einer eigenen Abbildung des Risiko-Enums auf Pillen-Ton oder -Wort gesucht wird THEN gibt es keinen Fund.
- [ ] GIVEN SSR-Render `TripStageRow` und `StageCardM` mit `risk="orange"` WHEN gerendert THEN `data-tone="orange"` und „Kritisch“ (EN „Critical“); der bestehende Test `etappen_pille_vier_stufen_3260.test.ts` bleibt grün.
- [ ] GIVEN Katalog DE und EN WHEN `katalog_schluessel_haben_verwender.test.ts` läuft THEN keine verwaisten Schlüssel, beide Sprachen gleiche Schlüsselmenge.
- [ ] Regression: komplette Frontend-Suite (`node --test`) und `svelte-check` grün; Prüfstand und Bausteine-Wächter ohne die gelöschten Komponenten grün.

## Acceptance Criteria

- **AC-1:** Given das Modul `frontend/src/routes/_home/cockpitHelpers.ts` / When es importiert wird / Then exportiert es weder `riskTone` noch den Typ `RiskPillTone`, und die übrigen Helfer der Startseite funktionieren unverändert.
  - Test: Import des realen Moduls, Prüfung der Export-Namen; kein Mock.

> Hinweis Test-Politik: AC-2 und AC-3 sichern einen strukturellen Zustand des Quelltexts (toter Code entfernt, genau eine Risiko→Pille-Abbildung) im Stil der bestehenden Bausteine-Wächter. Die zugehörigen Tests tragen die Markierung `// doc-compliance-test`. Der Verhaltensnachweis für Nutzer liegt in AC-4 (SSR-Render über svelte/server).

- **AC-2:** Given der Quelltext der Frontend-Anwendung / When nach `StageList` und `StageDetailRow` gesucht wird / Then existieren beide Komponentendateien nicht mehr, und keine Datei (Export, Prüfstand, Anker, Wächter-Liste) verweist auf sie.
  - Test: Dateisystem-Existenzprüfung plus Suche über `frontend/src`.

- **AC-3:** Given alle Quelldateien unter `frontend/src` / When nach einer Abbildung des Etappen-Risikos (green, yellow, orange, red) auf Pillen-Ton oder Pillen-Wort gesucht wird / Then liegt sie ausschließlich in `stageRisk.ts`; das Schaufenster `StagePill` (anderes Modell high/med/low) ist ausgenommen.
  - Test: Wächtertest über das Dateisystem, rot vor der Änderung, grün danach.

- **AC-4:** Given eine Etappe mit Stufe orange / When die Hub-Übersicht (`TripStageRow`) oder die mobile Karte (`StageCardM`) gerendert wird / Then zeigt die Pille weiterhin `data-tone="orange"` und „Kritisch“, in Englisch „Critical“.
  - Test: bestehender SSR-Test `etappen_pille_vier_stufen_3260.test.ts` unverändert grün.

- **AC-5:** Given die Nutzertexte-Kataloge DE und EN / When die Schlüssel auf Verwender geprüft werden / Then gibt es keine verwaisten Schlüssel der gelöschten Komponenten, und DE und EN enthalten dieselben Schlüssel; genutzte Schlüssel (z. B. `trip.etappe.distanz`) bleiben.
  - Test: `katalog_schluessel_haben_verwender.test.ts` plus Paritätsprüfung der Kataloge.

- **AC-6:** Given der gesamte Stand nach dem Aufräumen / When die Frontend-Testsuite mit `node --test` und `svelte-check` läuft / Then sind beide grün, ohne Ausnahmelisten zu erweitern.
  - Test: vollständiger Lauf beider Prüfungen als Regressionsnachweis.

- **AC-7:** Given Staging mit einem Trip, der eine Etappe der Stufe orange hat / When die Hub-Übersicht dieses Trips geöffnet wird / Then zeigt die Etappenzeile in Deutsch „Kritisch“ und in Englisch „Critical“ in Orange.
  - Test: Kontrollblick auf `https://staging.gregor20.henemm.com` (DE und EN) in `/e2e-verify`; bestätigt, dass sich für Nutzer nichts geändert hat.

## Definition of Done

- Neue Wächtertests (AC-1 bis AC-3) rot vor, grün nach der Änderung; bestehender SSR-Test der vierstufigen Etappen-Pille (AC-4) bleibt grün.
- Frontend-Testsuite (`node --test`) und `svelte-check` komplett grün; Katalog-Test „Schlüssel haben Verwender“ grün, DE/EN parallel.
- Adversary mit Mutations-Gegenprobe (Wirkort: `riskToPill` in `stageRisk.ts`; Gegenprobe: zweite Risiko→Pille-Abbildung in einer anderen Datei macht AC-3 rot).
- Alle 6 CI-Checks grün, Merge per Pull Request.
- Deploy: Staging, `/e2e-verify` mit Kontrollblick Hub-Übersicht (orange-Etappe, DE „Kritisch“, EN „Critical“), Prod-Deploy, Selftest Exit 0.
- Issue #3774 mit Ergebnis kommentiert und geschlossen; Vermerk in #3260 Schritt 3.

## Known Limitations

- Nutzer sehen vor und nach der Änderung dasselbe; der Wert der Scheibe liegt in der Wartbarkeit, nicht in einer sichtbaren Korrektur. Der Staging-Kontrollblick bestätigt nur Unverändertheit der sichtbaren Pfade, gelöschte Komponenten sind nicht abnehmbar.
- Ob ein Staging-Trip eine echte orange-Etappe liefert, hängt vom Wetter ab; notfalls genügt der SSR-Nachweis aus AC-4.
- `StagePill` bleibt mit eigenem Modell bestehen; eine spätere Angleichung wäre eine eigene Entscheidung im Design-System.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0127 (Ein Katalog, eine Verarbeitung) für die App-Seite konsequent um
- **Rationale:** Löschen ist der kleinste dauerhafte Zustand; toter Code mit eigenem Wortschatz widerspricht der einen Quelle und braucht keinen eigenen Test.

## Changelog

- 2026-12-05: Initial spec created (Issue #3774, Variante C: tote Parallel-Abbildungen entfernen)
