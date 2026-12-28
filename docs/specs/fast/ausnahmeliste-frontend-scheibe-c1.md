---
entity_id: ausnahmeliste_frontend_scheibe_c1
type: refactor
created: 2026-12-28
updated: 2026-12-28
status: draft
workflow: ausnahmeliste-frontend-scheibe-c
supersedes: []
version: "1.0"
tags: [adr-0127, ratsche, frontend, katalog, issue-4020, issue-3825, issue-3260]
---

# Ausnahmeliste Frontend, Scheibe C1: Anzeige-Bausteine ohne Katalog-Ids (#4020)

## Approval

- [ ] Approved

## Purpose

Nach Scheibe B2 stehen 11 Funde auf der Ausnahmeliste des Frontends (ADR-0127 Nr. 3: Metrik-Wissen kommt nur über die API). Scheibe C1 beseitigt 7 davon, alle in Anzeige-Bausteinen und Design-System-Seiten, ohne Verhaltensänderung für Nutzer: `AlertRow` (2), `WIcon` (2), `_design-system/+page.svelte` (1), Demo-Zeilen der Einstelltabelle-Vorschau (2). Ratsche und Höchststand sinken von 11 auf 4. Die vier Funde in `corridorEditorState.ts` sind ein eigener Umbau (Trip-Korridor-Definitionen mit Einheit, Skala, Schritt, Defaults müssten aus dem Katalog kommen, Verhaltensrisiko) und werden Scheibe C2 in einem Folge-Issue unter Epic #3260/#3825. #4020 bleibt bis C2 offen.

## Source

- **File:** `frontend/src/lib/components/molecules/AlertRow.svelte`, `frontend/src/lib/components/ui/wicon/WIcon.svelte`, `frontend/src/lib/utils/weatherUtils.ts`, `frontend/src/routes/_design-system/+page.svelte`, `frontend/src/routes/_design/+page.svelte`, `frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts`
- **Identifier:** `TONE_MAP`, `KIND_MAP` (AlertRow), `kind === 'thunder'` / `'wind'` (WIcon), `WICON_KINDS`, Demo-Listen `orteMetriken`/`tripMetriken`

> **Schicht:** nur Frontend (SvelteKit) und Ratsche-Dateien. Kein Go-, kein Python-Code, kein Datenmodell, keine API-Änderung.
>
> **Querschnitt:** Trip/Ortsvergleich: berührt keinen Editor und kein geteiltes Reiter-Bauteil, nur Anzeige-Atome und Design-Seiten. Mandantentrennung: keine Nutzerdaten. Kanäle: E-Mail/Telegram/SMS/Premium-SMS unberührt. `AlertRow` hat außerhalb der Design-System-Seite keinen Aufrufer.

## Estimated Scope

- **LoC:** App-Code ca. +25/-45, Testcode ca. +40/-45
- **Files:** 6 App-Dateien, 2 Ratsche-Dateien, 3 Testdateien plus 2 E2E-Dateien (reine Id-Umbenennung)
- **Effort:** small bis medium. Die Zeilenbilanz ist negativ; die Dateizahl ergibt sich aus der Umbenennung der Demo-Ids in den E2E-Tests.

## Scope

In C1: die drei Anzeige-Bausteine plus Demo-Daten wie oben, Anpassung ihrer Tests, Ratsche 11 → 4. Nicht in Scope: `corridorEditorState.ts` (C2), jede sichtbare Änderung für Nutzer.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tests/helpers/katalog_verarbeitung_scan.py` | Ratsche | Scanner (nur lesen) |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche | Höchststand 11 → 4 (nur schrumpfen) |
| ADR-0127 Nr. 3 | Architektur | Frontend bezieht Metrik-Wissen über die API |

## Implementation Details

- **WIcon:** Die zwei Symbole heißen nach ihrer Gestalt, nicht nach der Metrik: `thunder` → `bolt` (Blitz), `wind` → `breeze` (Windlinien). Das ist Anzeige-Vokabular des Symbolsatzes, kein Metrik-Wissen. Betroffen: Typ `WIconKind` in `weatherUtils.ts`, die Verzweigung in `WIcon.svelte`, `WICON_KINDS` und `_design/+page.svelte`.
- **AlertRow:** `TONE_MAP` und `KIND_MAP` entfallen. `Alert` bekommt die optionalen Felder `icon?: WIconKind` (Default `breeze`, wie bisher der Rückfall) und `tone?: 'bad' | 'warn'` (Default `warn`); wer die Zeile benutzt, sagt Symbol und Ton selbst an. Das Feld `kind` bleibt als freies Etikett erhalten, wird aber nicht mehr abgebildet. Die Aufrufe der Design-System-Seite geben `icon`/`tone` ausdrücklich an und zeigen dieselben Symbole und Töne wie bisher.
- **Demo-Zeilen (Einstelltabelle-Vorschau):** Die Zeilen-Ids der Vorschau tragen das Präfix `demo_` (z. B. `demo_wind`); sie sind reine Vorschau-Ids und keine Katalog-Ids. Die zwei E2E-Dateien zur Seite werden mit umbenannt (nur Ids).
- **Tests:** Die Dateiinhalt-Tests `#417` zu `KIND_MAP`/`TONE_MAP` (`molecules.test.ts`) werden durch einen Verhaltenstest ersetzt (gerenderte `AlertRow` zeigt das angegebene Symbol und den angegebenen Ton; ohne Angabe Rückfall). Der Test `#577` zum Blitz-Pfad nennt `bolt`.
- **Ratsche:** `ein_katalog_ausnahmen.json` per `scanne_frontend --schreibe-ausnahmen` neu erzeugen, `hoechststand` und `HOECHSTSTAND` auf 4, Kommentarzeile `#4020 C1: -7`.

## Expected Behavior

- **Input:** Frontend-Stand nach B2 (Ausnahmeliste 11).
- **Output:** Keine der sieben Stellen enthält mehr Katalog-Kennungen als Wörterbuch, Liste oder Verzweigung; Ausnahmeliste 4 (nur `corridorEditorState.ts`).
- **Side effects:** Für Nutzer keine sichtbare Änderung: Design-System-Seiten und alle Wetter-Symbole sehen aus wie vorher. Keine neuen Abhängigkeiten, keine Speicherschlüssel.

## Acceptance Criteria

- **AC-1:** Given der Symbolsatz `WIcon` / When die Symbole `bolt` und `breeze` gerendert werden / Then zeigen sie dieselbe Zeichnung (Blitz bzw. Windlinien) wie bisher `thunder` und `wind`, und kein Symbolname im Symbolsatz ist eine Metrik-Kennung des Katalogs.
  - Test: Frontend-Test auf die gerenderten SVG-Pfade je Symbol; Ratsche zählt die zwei WIcon-Funde nicht mehr.

- **AC-2:** Given eine `AlertRow` mit angegebenem `icon` und `tone` / When sie in der Variante „icon“ gerendert wird / Then erscheint genau dieses Symbol in der Farbe des angegebenen Tons (Gefahr rot, Warnung gelb), und ohne Angabe erscheint das Rückfall-Symbol `breeze` im Ton Warnung; `AlertRow` enthält keine Zuordnungstabelle von Metrik-Kennungen mehr.
  - Test: Komponententest mit gerenderter Komponente (Symbol und Farbe geprüft), Ratsche zählt die zwei AlertRow-Funde nicht mehr.

- **AC-3:** Given die Seite `/_design-system` / When sie geöffnet wird / Then zeigt die Alert-Galerie dieselben Symbole und Töne wie vor der Änderung (Gewitter-Zeilen mit Blitz im Ton Gefahr, Wind-Zeilen mit Windlinien, Regen mit Regensymbol), und die Symbolliste der Seite führt `bolt` und `breeze`.
  - Test: Frontend-Test der Seite bzw. Aufrufdaten; Sichtprüfung der Seite auf Staging nach dem Deploy.

- **AC-4:** Given die Vorschau `/_design-system/einstelltabelle` / When die Tabellen für Trip und Orte angezeigt und bedient werden (Haken, Darstellung Roh/Einfach, Umsortieren, Hinweise) / Then verhalten sie sich unverändert; die Zeilen tragen Ids mit Präfix `demo_`, die keine Katalog-Ids sind.
  - Test: bestehende E2E-Tests `einstelltabelle-bausteine` und `einstelltabelle-umbruch-griff-3510` laufen mit den umbenannten Ids grün.

- **AC-5:** Given die Ratsche „ein Katalog, eine Verarbeitung“ / When sie gegen das Frontend läuft / Then meldet sie genau 4 Funde (alle in `corridorEditorState.ts`), Ausnahmeliste und Höchststand stehen auf 4, und ein zusätzlicher Fund würde den Test rot machen.
  - Test: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (Zahl 4, Mutations-Gegenprobe: ein neues `kind === 'wind'` in einer Svelte-Datei lässt ihn scheitern).

## Test Plan

- Zuerst rot (TDD): neue Komponententests für `AlertRow` (Symbol und Ton aus den Angaben, Rückfall), `WIcon` (`bolt`/`breeze` zeichnen die alten Pfade), Ratsche-Zahl 4. Danach grün.
- Betroffene bestehende Tests: `molecules.test.ts` (#417 ersetzt), `issue_577_atoms_design_fidelity.test.ts`, `bausteine_waechter_regeln.ts`, E2E `einstelltabelle-bausteine`, `einstelltabelle-umbruch-griff-3510`, `issue-313-design-showcase`.
- Ratsche: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`.
- Nach dem Deploy: `/e2e-verify` gegen Staging, Sichtprüfung `/_design-system` und `/_design-system/einstelltabelle`.

## Definition of Done

- [ ] Alle ACs belegt, Ausnahmeliste und Höchststand 4, `svelte-check` und Frontend-Tests grün
- [ ] CI (6 Checks) grün, gemergt, Staging-Prüfung und Selftest bestanden
- [ ] Folge-Issue für C2 (`corridorEditorState.ts`) unter Epic #3260/#3825 angelegt, #4020 bleibt offen bis C2
