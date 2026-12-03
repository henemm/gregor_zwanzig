---
entity_id: feat_3587_orte_ein_ort_anlegen
type: feature
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: s6a-orte-ein-ort-anlegen
tags: [frontend, orte, anlegen, ein-ort, i18n, epic-2791, s6]
---

# Orte mit einem Ort anlegen und Einzahl „1 Ort“ (S6a, #3587)

## Approval

- [ ] Approved

Freigabe-Grundlage: PO-Entscheidung ADR-0107 Nr. 1 („Ein Abo hat 1..n Orte“), #2798 Umfang 2 („Anlegen mit einem Ort möglich“), ADR-0124 Nr. 10 („Kein Text setzt mehrere Orte voraus … nicht ‚1 Orte‘“).

## Purpose

Wer nur das Wetter an einem Ort will, muss heute im Anlege-Assistenten der Orte zwei Orte wählen; erst dann werden „Wetter“, „Zustellung“ und „Aktivieren“ frei. Server und Hub erlauben einen Ort längst, Mail, Telegram, SMS und Premium-SMS liefern ihn (#3122). Diese Scheibe nimmt die Untergrenze 2 aus dem Assistenten und ersetzt „1 Orte“ in Status-Zeile und Startseite durch „1 Ort“.

## Source

- **File:** `frontend/src/lib/components/compare-new/CompareNewEditor.svelte`, `frontend/src/lib/components/compare/steps/Step2Orte.svelte`, `frontend/src/lib/components/molecules/CompareStatusRow.svelte`, `frontend/src/routes/_home/cockpitHelpers.ts`, Kataloge `frontend/src/lib/i18n/messages/{de,en}/{vergleich,bausteine}.json`
- **Identifier:** `orteOk`, `orteContinueReady`, `restOrte`, `counterText`, `counterColor`, `denseCounterText`

> **Schicht-Hinweis:** Nur Frontend. Go-API und Python-Core prüfen keine Ortszahl (geprüft: `internal/handler/compare_preset.go` `validateComparePreset`), keine Änderung dort.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Orte-Teilung (ADR-0097):** keine neue Komponente; die Änderung steht in der compare-eigenen Orte-Auswahl (Orte-Tab ist laut CLAUDE.md compare-eigen) und im geteilten Freischaltungs-Kern nur über dessen Booleans.
> - **Mandantentrennung:** keine neue Datenbewegung; Anlegen nutzt den bestehenden Endpunkt mit Auth-Kontext.
> - **Kanäle (ADR-0095):** Ein-Ort-Ausgabe aller vier Kanäle ist durch #3122 AC-36 belegt; hier unverändert.
> - **DE/EN (ADR-0104):** alle geänderten Texte in beiden Katalogen; Mehrzahl über `listen.anzahl.orte` (`.one`/`.other`).

## Estimated Scope

- **LoC:** ca. +25/-20 Produktiv/Katalog, Tests ca. +120/-40
- **Files:** ca. 8 MODIFY Produktiv/Katalog, ca. 14 MODIFY Tests, 1 CREATE Test
- **Effort:** medium

## Scope

**In:** Untergrenze im Assistenten (Schritt „Orte“, Freischaltung Wetter/Zustellung, „Mit Standardwerten anlegen“, Aktivieren), Zähler- und Sperrtexte, „1 Ort“ in Status-Zeile und Startseite.
**Out:** Hinweis „viel — Empfehlung 3–5“ ab sechs Orten (bleibt, kein Ranking), Mail-/Kanal-Ausgabe (#3122), Validator (#3588), Staging-Specs außerhalb der Kern-Schicht (werden mit angepasst, laufen in der Mac-Abnahme).

## Dependencies

| Abhängigkeit | Art | Zweck |
|---|---|---|
| `shared/anlegeLockEngine.ts` (`tailUnlocked`, `canFinish`, `canFinishMitStandardwerten`) | bestehend, unverändert | Freischaltung aus Booleans |
| `listen.anzahl.orte` (`.one`/`.other`) | bestehend | Einzahl/Mehrzahl |
| `$tn` / `trn` (`frontend/src/lib/i18n`) | bestehend | Mehrzahl-Auswahl |

## Implementation Details

1. `CompareNewEditor.svelte`: Konstante `MIN_ORTE = 1`; `orteOk` und `orteContinueReady` = `pickedIds.length >= MIN_ORTE`; mobil `restOrte = MIN_ORTE - pickedIds.length`.
2. `Step2Orte.svelte`: Schwelle `n < 1` statt `n < 2` in `counterText`, `counterColor`, `denseCounterText`.
3. Kataloge (DE / EN):
   - `vergleich.anlegen.sperre_wetter`: „erst einen Ort auswählen“ / „select a location first“
   - `vergleich.orte.min_erforderlich`: „min. 1 erforderlich“ / „min. 1 required“
   - `vergleich.orte.min_kurz`: „min. 1“ / „min. 1“
   - `vergleich.neu.min_orte`: „mind. einen Ort auswählen“ / „select at least one location“
4. `CompareStatusRow.svelte:53` und `cockpitHelpers.ts:282`: `listen.anzahl.orte` mit Zahl über `$tn`/`trn` statt `bausteine.vergleich.orte_anzahl`; den dann ungenutzten Schlüssel aus beiden `bausteine.json` entfernen.
5. Bestands-Tests, die die Regel 2 oder die alten Texte festschreiben, sinngemäß auf 1 umstellen (Liste: `docs/context/s6a-orte-ein-ort-anlegen.md`, Abschnitt „Tests …“), nicht löschen.

## Expected Behavior

- **Input:** Nutzer wählt im Anlege-Assistenten der Orte genau einen Ort.
- **Output:** Schritt „Orte“ gilt als erledigt, „Weiter“ und die Reiter Wetter/Zustellung sind frei, Aktivieren bzw. „Mit Standardwerten anlegen“ ist möglich, sobald die übrigen Pflichtangaben stimmen; der Zähler zeigt „passt“. Mit null Orten bleibt alles gesperrt mit den neuen Texten. Status-Zeile und Startseite zeigen „1 Ort“ / „1 location“.
- **Side effects:** keine.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `frontend/src/lib/components/compare-new/__tests__/anlegen_ein_ort_3587.test.ts` (Vitest, echte Komponenten über `@testing-library/svelte`, kein Mock der geprüften Logik):

- `ac1_ein_ort_schaltet_wetter_und_weiter_frei` – Editor mit Name + einem Ort, je einmal Computer- und Handy-Breite: Weiter-Knopf (Desktop) bzw. mobiler Weiter-Knopf aktiv, Reiter Wetter nicht gesperrt, Schritt Orte erledigt.
- `ac2_null_orte_bleibt_gesperrt_mit_neuem_text` – ohne Ort: Weiter gesperrt, Hinweis „mind. einen Ort auswählen“, Reiter-Sperre „erst einen Ort auswählen“.
- `ac3_zaehler_ein_ort_passt` – `Step2Orte` mit einem Ort: Zähler „passt“, keine Warnfarbe; mit null Orten „min. 1 erforderlich“ bzw. dicht „min. 1“.
- `ac4_mit_standardwerten_anlegen_ab_einem_ort` – Name + ein Ort + Standardwerte-Katalog: „Mit Standardwerten anlegen“ freigegeben; der Klick schickt genau eine Anlage-Anfrage, deren `location_ids` genau den einen Ort enthält (abgefangener `fetch`, wie in `compare_new_editor_postet_einmal.test.ts`).
- `ac5_einzahl_status_zeile_und_startseite` – `CompareStatusRow` mit einem Ort zeigt „1 Ort“, mit drei „3 Orte“; `cockpitHelpers` liefert für einen Ort „1 Ort“ (EN „1 location“).
- `ac6_en_texte` – EN-Katalog: „select at least one location“, „select a location first“, „min. 1 required“.

## Acceptance Criteria

- **AC-1:** Given der Anlege-Assistent der Orte mit Namen und genau einem gewählten Ort, When der Nutzer auf den Schritt „Orte“ schaut, Then ist „Weiter“ aktiv, der Reiter „Wetter“ nicht gesperrt und der Schritt „Orte“ als erledigt markiert (Computer und Handy).

- **AC-2:** Given der Anlege-Assistent ohne gewählten Ort, When der Nutzer den Schritt „Orte“ sieht, Then bleibt „Weiter“ gesperrt mit dem Hinweis „mind. einen Ort auswählen“, und der gesperrte Reiter „Wetter“ nennt „erst einen Ort auswählen“; nirgends steht mehr „2 Orte“.

- **AC-3:** Given die Orte-Auswahl mit genau einem Ort, When der Zähler angezeigt wird, Then steht dort „passt“ ohne Warnfarbe; bei null Orten „min. 1 erforderlich“ (am Handy „min. 1“).

- **AC-4:** Given Name, ein Ort und geladene Standardwerte, When der Nutzer „Mit Standardwerten anlegen“ bzw. nach Wetter und Zustellung „Aktivieren“ wählt, Then ist die Aktion möglich und legt das Abo mit genau einem Ort an.

- **AC-5:** Given ein Orte-Abo mit einem Ort, When Status-Zeile oder Startseite die Ortszahl zeigen, Then steht dort „1 Ort“ (EN „1 location“), bei drei Orten „3 Orte“ („3 locations“).

- **AC-6:** Given die englische Oberfläche, When dieselben Zustände wie in AC-2 und AC-3 gezeigt werden, Then lauten die Texte „select at least one location“, „select a location first“ und „min. 1 required“.

## Definition of Done

- [ ] AC-1 bis AC-6 durch den neuen Test belegt, vorher rot
- [ ] Angepasste Bestands-Tests grün, Frontend-Kern-Suite ohne neue Fehler
- [ ] Adversary VERIFIED mit Mutations-Gegenprobe
- [ ] PR mit 6 CI-Checks grün, Label `wartet-staging-abnahme` (Staging-Abnahme und Livegang in der Mac-Sitzung)

## Changelog

- 2026-11-30: Erstfassung (Cloud-Sitzung, Epic #2791 S6).
