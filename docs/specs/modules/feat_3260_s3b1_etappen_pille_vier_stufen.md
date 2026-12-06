---
entity_id: feat_3260_s3b1_etappen_pille_vier_stufen
type: feature
created: 2026-12-02
updated: 2026-12-02
status: approved
supersedes: [fix_1223_cockpit_stage_risk_colors (PO-Mapping drei Wörter)]
version: "1.0"
workflow: feat-3260-s3b-etappen-pille
tags: [etappen-pille, frontend, i18n, ampel, issue-3260]
---

# Etappen-Pille kennt vier Stufen: Orange „Kritisch“ (Issue #3260, Schritt 3, Scheibe B1)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Entscheid E5, Festlegung T5, AC-3.3). Auftrag autark, keine erneute Freigabe-Frage.

## Purpose

Die Etappen-Pille der App zeigt heute drei Stufen (OK, Achten, Risiko). Das Briefing kennt vier Ampelfarben. Diese Scheibe bringt der App die vierte Stufe bei: Orange zeigt das Wort „Kritisch“ (Englisch „Critical“) in einem Orange-Ton. Die Scheibe ist rein Anzeige und kommt zuerst, damit ein vom Kern gelieferter Wert `orange` nie als neutrales „—“ erscheint, sobald Scheibe B2 ihn liefert.

## Source

- **File:** `frontend/src/lib/utils/stageRisk.ts`
- **Identifier:** `type StageRisk`, `interface RiskPill`, `function riskToPill`
- **Weitere Stellen:** `frontend/src/lib/types.ts` (`StageWeatherResult.risk`), `frontend/src/lib/components/ui/pill/Pill.svelte`, `frontend/src/app.css`, `frontend/src/lib/components/trip-detail/TripStageRow.svelte`, `frontend/src/lib/i18n/messages/{de,en}/bausteine.json`

Schicht: nur Frontend (SvelteKit). Go-API und Python-Core bleiben unberührt.

## Estimated Scope

- **LoC:** Produkt ca. 25 bis 35, Tests ca. 60 bis 80
- **Files:** 7 Produktdateien (je wenige Zeilen), 3 Testdateien angepasst, 1 neu
- **Effort:** small

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/utils/stageRisk.ts` | MODIFY | `StageRisk` um `'orange'` erweitert, `RiskPill.tone` um `'orange'`; `riskToPill('orange')` liefert Ton `orange` und Wort `tr('bausteine.risiko.orange')`. Grün, Gelb, Rot und leer („—“) unverändert. Keine Metrik- oder Schwellenliste. |
| `frontend/src/lib/types.ts` | MODIFY | `StageWeatherResult.risk` um `'orange'` erweitert. |
| `frontend/src/lib/components/trip-detail/TripStageRow.svelte` | MODIFY | Eigener Prop-Typ `risk` nutzt `StageRisk` aus `stageRisk.ts` statt einer zweiten Stufenliste (sonst wäre Orange dort ein Typfehler). |
| `frontend/src/lib/components/ui/pill/Pill.svelte` | MODIFY | Ton `orange` in `PillTone` ergänzt (`data-tone="orange"`). |
| `frontend/src/app.css` | MODIFY | Regel für `[data-slot="pill"][data-tone="orange"]` in Pill-Abschnitt: Fläche aus Token `--g-ampel-orange` (leichte Tönung), Schriftfarbe aus neuem Text-Token `--g-ampel-orange-text` (hell und dunkel je eigener Wert, Kontrast gegen die tatsächliche Pillen-Fläche mindestens 4,5:1). |
| `frontend/src/lib/i18n/messages/de/bausteine.json`, `frontend/src/lib/i18n/messages/en/bausteine.json` | MODIFY | Neu `bausteine.risiko.orange`: DE „Kritisch“, EN „Critical“, neben `rot`/`gelb`/`gruen`. |
| `frontend/src/lib/utils/__tests__/stageRisk.test.ts` | MODIFY | Fälle für `orange` und Unverändert-Fälle. |
| `frontend/src/lib/utils/__tests__/hilfstexte_sprache.test.ts`, `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts` | MODIFY | Vier Wörter DE/EN, neuer Schlüssel in der Schlüsselliste. |
| `frontend/src/lib/components/trip-detail/__tests__/etappen_pille_vier_stufen_3260.test.ts` | CREATE | SSR-Render (svelte/server, kein Mock) von `TripStageRow` und `StageCardM` mit `risk="orange"`; Kontrast-Messung des Orange-Tons aus `app.css`. |

Verbraucher, die über `stageRisk.ts` mitziehen und keine eigene Änderung brauchen: `frontend/src/lib/components/trip-detail/HubOverview.svelte` (reicht an `TripStageRow`), `frontend/src/lib/components/mobile/StageCardM.svelte` (`riskToPill`), `frontend/src/lib/components/edit/EditStagesPanelNew.svelte` (reicht an `StageCardM`).

Nicht betroffen: Backend (`src/services/stage_weather.py`, `api/`, Go-Proxy), `docs/reference/api_contract.md` (Scheibe B2), `StageDetailRow.svelte`/`StageList.svelte` (nicht gemountet, eigene Abbildung), `frontend/src/routes/_home/cockpitHelpers.ts` (`riskTone`) und `StagePill.svelte` (eigener Pfad, Nebenbefund), Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (darf nicht wachsen).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/lib/utils/stageRisk.ts` (`riskToPill`) | Modul | eine Abbildung Stufe → Ton und Wort für alle vier Verbraucher |
| `frontend/src/lib/i18n/index.ts` (`tr`) | Modul | Wort aus dem Katalog, reaktiv per `$locale` |
| `--g-ampel-orange` in `frontend/src/app.css` | Token | Orange der Frontend-Ampel (`#d4530a`, besteht seit #2913) |
| `frontend/src/lib/__tests__/ampel_tokens_kontrast.test.ts` | Test | bestehende Messweise des Kontrasts aus `app.css`, Vorbild für den neuen Test |
| ADR-0127 (Ein Katalog, eine Verarbeitung), ADR-0106 (Profil-Ampel), `docs/reference/design_system.md` | ADR/Doku | keine eigene Schwelle im Frontend; Kontrast WCAG-AA 4,5:1 |
| Issue #3260 (E5, T5, AC-3.3, Pflicht-Nachtrag P1 bis P3) | Auftrag | Anforderung |

Kanäle: nur App-Anzeige. Mail, Telegram, SMS und Premium-SMS sind nicht betroffen.

## Implementation Details

- Wort aus dem Katalog: `bausteine.risiko.orange` (DE „Kritisch“, EN „Critical“). Das Wort beschreibt, die Farbe bewertet (ADR-0007, ADR-0106). `alarme.stufe.critical` bleibt unberührt und wird nicht wiederverwendet.
- Ton: `riskToPill` liefert für Orange `{ tone: 'orange', label }`. `Pill.svelte` reicht den Ton als `data-tone="orange"` durch; die Optik steht ausschließlich in `app.css`.
- Kontrast (Design-Leitprinzip „Hoher Kontrast = Lesbarkeit“): Das Token `--g-ampel-orange` (`#d4530a`) erreicht auf weißer Karte rechnerisch nur rund 4,2:1 und auf der getönten Pillen-Fläche weniger. Als Schriftfarbe taugt es deshalb nicht. Die Schrift bekommt ein dunkleres Text-Token `--g-ampel-orange-text`, je Modus (hell/dunkel) so gewählt, dass Schrift gegen die tatsächliche Pillen-Fläche mindestens 4,5:1 erreicht. Die Fläche selbst nutzt `--g-ampel-orange` als leichte Tönung, wie bei `good`/`warn`/`bad`.
- Eine Stufenliste: `TripStageRow` übernimmt den Typ `StageRisk`, damit keine zweite Liste entsteht. Keine neue Metrik- oder Schwellenliste im Frontend.
- Unbekannte Werte und `null`/`undefined` bleiben neutral „—“ (kein Falsch-Grün, kein Falsch-Orange).
- Reihenfolge: Frontend zuerst. Bis Scheibe B2 `orange` liefert, ändert sich für Nutzer nichts.

Überholt:

- PO-Mapping #1223 (drei Wörter OK/Achten/Risiko, `docs/specs/_archive/modules/fix_1223_cockpit_stage_risk_colors.md`) ist durch E5 abgelöst: Es gibt vier Wörter. Die Zusicherungen „drei Stufen“ in `stageRisk.test.ts`, `hilfstexte_sprache.test.ts` und `deutsch_unveraendert.test.ts` werden umgeschrieben, nicht umgangen.

## Expected Behavior

- **Input:** `risk` einer Etappe: `green`, `yellow`, `orange`, `red` oder fehlend.
- **Output:** Pille in vier Stufen: OK (grün), Achten (gelb), Kritisch bzw. Critical (orange), Risiko bzw. Risk (rot); fehlend: „—“ neutral.
- **Side effects:** Keine. Neue Schriftfarben-Variable in `app.css`, kein neues Schema, keine neue Berechtigung, keine Speicher- oder Datenänderung. Solange das Backend nur grün/gelb/rot liefert, sieht der Nutzer keinen Unterschied.

## Test Plan

### Automated Tests (TDD RED)

Test-Läufer ist `node:test` mit `--experimental-strip-types` (kein Vitest im Frontend); Komponenten werden per SSR-Render (`svelte/server`) geprüft, Soll-Wörter als Literale, kein Mock-Theater.

- [ ] GIVEN `risk` orange, Sprache Deutsch WHEN `riskToPill` THEN `{ tone: 'orange', label: 'Kritisch' }`; Englisch: `'Critical'`.
- [ ] GIVEN grün, gelb, rot, `null`, `undefined`, unbekannter Text WHEN `riskToPill` THEN exakt wie vor der Änderung (good/OK, warn/Achten, bad/Risiko, neutral/„—“).
- [ ] GIVEN `fetchStageRisk` mit Antwort `risk: "orange"` WHEN die Map gebaut wird THEN steht `orange` in der Map (Pfad von HubOverview und EditStagesPanelNew).
- [ ] GIVEN SSR-Render `TripStageRow` mit `risk="orange"` WHEN gerendert THEN enthält die Pille `data-tone="orange"` und den Text „Kritisch“ (Englisch „Critical“); Pille ist nicht neutral.
- [ ] GIVEN SSR-Render `StageCardM` mit `risk="orange"` WHEN gerendert THEN Pille mit `data-tone="orange"` und „Kritisch“.
- [ ] GIVEN SSR-Render beider Komponenten mit grün/gelb/rot/ohne WHEN gerendert THEN Töne und Wörter unverändert.
- [ ] GIVEN `app.css` WHEN Schrift-Token `--g-ampel-orange-text` gegen die Pillen-Fläche (Fläche über Kartenhintergrund gemischt) gemessen wird THEN Kontrast mindestens 4,5:1 in Hell und Dunkel.
- [ ] GIVEN Katalog DE und EN WHEN `bausteine.risiko.orange` gelesen wird THEN „Kritisch“ bzw. „Critical“; Schlüssel in der Schlüsselliste von `deutsch_unveraendert.test.ts`.
- [ ] GIVEN Ratsche „Ein Katalog, eine Verarbeitung“ WHEN sie läuft THEN `HOECHSTSTAND` und Ausnahmeliste unverändert, keine neuen Funde in `stageRisk.ts`.
- [ ] Typprüfung: `svelte-check` grün (alle vier Verbraucher akzeptieren `'orange'`).

Regression grün: `stageRow_pill_render.test.ts`, `ampel_tokens_kontrast.test.ts`, `keine_hartkodierten_nutzertexte.test.ts`.

## Acceptance Criteria

- **AC-1:** Given eine Etappe mit Stufe orange und Sprache Deutsch / When die Etappen-Pille gebaut wird / Then zeigt sie das Wort „Kritisch“ in einem Orange-Ton, in Englisch „Critical“.
  - Test: `riskToPill('orange')` in beiden Sprachen; Soll als Literal (AC-3.3).

- **AC-2:** Given Etappen mit den Stufen grün, gelb, rot oder ohne Angabe / When die Pille gebaut wird / Then bleiben OK (grün), Achten (gelb), Risiko (rot) und das neutrale „—“ unverändert, und ein unbekannter Wert wird nie grün oder orange.
  - Test: Alle bisherigen Fälle aus `stageRisk.test.ts` plus unbekannter Text; Töne und Wörter von Hand.

- **AC-3:** Given die Trip-Übersicht (HubOverview) mit einer Etappe der Stufe orange / When die Etappenzeile erscheint / Then zeigt sie „Kritisch“ im Orange-Ton statt „—“.
  - Test: SSR-Render von `TripStageRow` (die Zeile der Übersicht) mit `risk="orange"`; HubOverview lädt die Stufe im Browser über `fetchStageRisk`, dessen Weitergabe von `orange` ein eigener Test belegt.

- **AC-4:** Given die Etappenzeile der Trip-Detailansicht (TripStageRow) mit Stufe orange / When sie gerendert wird / Then trägt die Pille den Orange-Ton und den Text „Kritisch“, in Englisch „Critical“.
  - Test: SSR-Render `TripStageRow` mit `risk="orange"`, Deutsch und Englisch.

- **AC-5:** Given die mobile Etappenkarte (StageCardM) mit Stufe orange / When sie gerendert wird / Then zeigt die Pille „Kritisch“ im Orange-Ton.
  - Test: SSR-Render `StageCardM` mit `risk="orange"`.

- **AC-6:** Given das Etappen-Panel im Trip-Editor (EditStagesPanelNew) mit einer Etappe der Stufe orange / When die Karte der Etappe erscheint / Then zeigt sie „Kritisch“ im Orange-Ton.
  - Test: Das Panel reicht die Stufe aus `fetchStageRisk` an `StageCardM` weiter (Test AC-5 für die Karte, Test der Map-Weitergabe für den Abruf); `svelte-check` bestätigt den erweiterten Typ in beiden Komponenten.

- **AC-7:** Given der Orange-Ton der Pille / When Schrift und Pillen-Fläche gemessen werden / Then erreicht der Kontrast im hellen und im dunklen Modus mindestens 4,5:1 (WCAG-AA).
  - Test: Kontrast-Messung aus `app.css` nach dem Muster von `ampel_tokens_kontrast.test.ts`, Schrift gegen die tatsächliche Pillen-Fläche.

- **AC-8:** Given der Auftrag „keine neue Metrik- oder Schwellenliste im Frontend“ (Pflicht-Nachtrag #3260) / When die Ratsche „Ein Katalog, eine Verarbeitung“ läuft / Then wächst weder `HOECHSTSTAND` noch die Ausnahmeliste, und `stageRisk.ts` löst keinen Fund aus.
  - Test: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` grün ohne Änderung der Ausnahmeliste.

## Definition of Done

- Neue und angepasste Frontend-Tests rot vor, grün nach der Änderung; `svelte-check` und `frontend-test` grün; Ratsche unverändert grün.
- Kein Backend-Verhalten geändert; kein Staging-Nachweis eines `orange`-Werts möglich, bis Scheibe B2 ausgeliefert ist. `/e2e-verify` prüft hier nur, dass die bestehenden drei Stufen unverändert erscheinen.
- Doku: Issue #3260 Schritt 3, Teilpunkt „App kennt vier Stufen“ abgehakt.

## Known Limitations

- Das Backend liefert bis Scheibe B2 weiterhin nur grün, gelb und rot. Die Pille zeigt „Kritisch“ also erst, wenn B2 `orange` sendet; bis dahin sieht der Nutzer keine Veränderung.
- Die offene Produktfrage zur Lesart von T5 („schlechteste Farbe, die das Briefing für die Etappe zeigt“: Variante A nur Stunden-Risikopunkt, Variante B jede getönte Zelle) gehört zu Scheibe B2 und wird dort vor der Spec per `AskUserQuestion` gestellt. B1 ist von der Antwort unabhängig.
- `HubOverview` und `EditStagesPanelNew` laden die Stufe im Browser (`$effect`); im SSR-Test ist das nicht ausführbar. Sie sind über `TripStageRow`, `StageCardM`, den Abruf-Test und `svelte-check` belegt, nicht über einen Gesamtrender.
- `StageDetailRow.svelte`/`StageList.svelte` (nicht gemountet), `riskTone` in `frontend/src/routes/_home/cockpitHelpers.ts` und `StagePill.svelte` kennen Orange nicht. Sie sind außerhalb des Auftrags (kein Drive-by) und werden als Nebenbefund erfasst.
- Kein Schema- oder Datenbestand betroffen (kein Backup-Hook, keine Migration).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0127 und ADR-0106 (Wörter beschreiben, Farbe bewertet) für die App-Seite um
- **Rationale:** Eine Abbildung in `stageRisk.ts`, Wort aus dem Katalog, Optik nur in `app.css`. Das dunklere Text-Token ist ein aus der Kontrastregel (WCAG-AA) abgeleiteter Tech-Lead-Entscheid, kein Eingriff in die Palette `--g-ampel-orange`.

## Changelog

- 2026-12-02: Initial spec created (Scheibe S3b-1: Etappen-Pille vier Stufen, Frontend; PO-Freigabe 2026-11-21)
