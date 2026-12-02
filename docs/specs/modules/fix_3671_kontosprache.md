---
entity_id: fix_3671_kontosprache
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
workflow: fix-3671-kontosprache
tags: [testinfrastruktur, e2e, staging, i18n]
---

# Fix #3671: Kontosprache im Staging-Setup auf Laufsprache setzen

## Approval

- [ ] Approved

## Purpose

Staging-Specs mit deutschen Erwartungen werden rot, wenn das geteilte Staging-Konto durch einen abgebrochenen Vorlauf dauerhaft auf Englisch steht (Sprache ist am Nutzer gespeichert, ADR-0104). Der gemeinsame Setup-Schritt setzt die Kontosprache deshalb vor jedem Lauf auf die Laufsprache und prüft sie.

## Source

- **File:** `frontend/e2e/kontosprache.ts` (neu), `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts`
- **Identifier:** `laufSprache`, `setzeKontosprache`

> Schicht: reiner Frontend-Testcode (`frontend/e2e/`), kein Produktcode, keine Go- oder Python-Änderung. Kein Trip/Compare-Pendant, keine Nutzerdaten-Bewegung (nur Spracheinstellung des Testkontos über den bestehenden Endpunkt), keine Kanal-Inhalte betroffen.

## Scope

Gemeinsamer Staging-Setup-Schritt setzt die Kontosprache auf die Laufsprache; Aufräumfehler in `laden.spec` beheben. Nur Testcode in `frontend/e2e/`.

## Estimated Scope

- **LoC:** ~70
- **Files:** 4
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/e2e/kontosprache.ts` | CREATE | Helfer `laufSprache(env)` und `setzeKontosprache(api, sprache)` |
| `frontend/e2e/kontosprache.test.ts` | CREATE | node:test mit aufzeichnender API-Attrappe (Muster `pruefkontoZugang.test.ts`) |
| `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` | MODIFY | nach Login Kontosprache = Laufsprache setzen, vor Schreiben von `storageState` |
| `frontend/e2e/s3a2794-teil3-laden.spec.ts` | MODIFY | `finally`: `page.unrouteAll({ behavior: 'ignoreErrors' })` |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `PUT/GET /api/auth/profile` | API | Teil-Update (Merge) der Kontosprache, `language` allein erlaubt |
| `frontend/e2e/stagingZugang.ts` | module | Umgebung der Staging-Zugangsdaten (`ausUmgebung`) |
| `RUNLANG` | Umgebungsvariable | von `spec-run --lang en` gesetzt, sonst ungesetzt (= de) |
| `frontend/e2e/pruefkontoZugang.test.ts` | Testmuster | Vorlage für node:test mit Attrappe |
| ADR-0104 | ADR | Sprache am Nutzer |

## Implementation Details

Die Kontosprache wird zentral im gemeinsamen Setup geheilt (21 Staging-Configs nutzen ihn), nicht in jeder umschaltenden Spec: Jeder Lauf beginnt mit definierter Sprache, egal was ein abgebrochener Vorlauf hinterließ.

- `laufSprache(env)`: liefert `en`, wenn `RUNLANG === 'en'`, sonst `de`.
- `setzeKontosprache(api, sprache)`: PUT `/api/auth/profile` mit `{language}`, danach GET zur Kontrolle; bei HTTP-Fehler oder abweichender Sprache Abbruch mit verständlicher Meldung (Konto, erwartete und gefundene Sprache).
- Setup: nach dem Login `setzeKontosprache(ctx, laufSprache(process.env))` mit dem angemeldeten Request-Kontext, dann erst `storageState`.
- `laden.spec`: `finally` räumt mit `page.unrouteAll({ behavior: 'ignoreErrors' })` auf, damit ein noch wartender Routen-Handler keinen Zweitfehler wirft.

Die Specs bleiben deutsch (AC-9/AC-15 sind deutsche ACs, Englisch deckt `s3a2794-teil3-englisch`). Verworfen: Specs zweisprachig machen; jede umschaltende Spec auf Vorwert-Restore umstellen (heilt keine Abbrüche).

## Expected Behavior

- **Input:** `RUNLANG` (en oder anders/leer), angemeldetes Staging-Konto in beliebiger Sprache.
- **Output:** Konto steht nach dem Setup auf der Laufsprache; sonst Abbruch mit Klartext.
- **Side effects:** Die Kontosprache des Testkontos wird verändert (Sollzustand je Lauf). Unter `--lang en` wird das EN-Konto auf `en` gesetzt.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `kontosprache.test.ts` (node --test): `laufSprache` für `RUNLANG=en`, ungesetzt, leer, `fr` (AC-1). Rot, solange `kontosprache.ts` fehlt.
- [ ] `kontosprache.test.ts`: `setzeKontosprache` mit aufzeichnender API-Attrappe: PUT vor GET, Erfolg, abweichende Sprache, PUT-Fehler, GET-Fehler je mit Klartext-Meldung (AC-2).

### Staging (nach Merge und Staging-Deploy)

- [ ] Konto per Profil-Aufruf auf `en` stellen, dann `ssh henemm-pruefen spec-run playwright.2794-s3a3.staging.config.ts e2e/s3a2794-teil3-zeilen.spec.ts e2e/s3a2794-teil3-laden.spec.ts` → grün (AC-3).
- [ ] Bericht des laden-Laufs enthält keinen Fehler „Route is already handled“ (AC-4).

## Acceptance Criteria

- **AC-1:** Given die Umgebung eines Testlaufs / When die Laufsprache bestimmt wird / Then ergibt `RUNLANG=en` die Sprache `en`, und ein ungesetzter, leerer oder anderer Wert ergibt `de`.
  - Test: `kontosprache.test.ts` prüft mehrere Klartext-Umgebungen (en, ungesetzt, leer, `fr`) auf das Ergebnis.

- **AC-2:** Given ein angemeldetes Konto im Setup-Schritt / When der Setup die Kontosprache per PUT `/api/auth/profile {language}` auf die Laufsprache setzt und per GET kontrolliert / Then gilt die Laufsprache; weicht sie ab oder schlägt ein Aufruf fehl, bricht der Setup mit verständlicher Meldung ab, statt dass Specs später mit falscher Sprache rot werden.
  - Test: `kontosprache.test.ts` mit aufzeichnender API-Attrappe prüft Aufrufreihenfolge (PUT, dann GET), Erfolgsfall, abweichende Sprache und fehlschlagenden PUT/GET mit Fehlermeldung.

- **AC-3:** Given das geteilte Staging-Konto stand vor dem Lauf auf `en` / When die Specs `s3a2794-teil3-zeilen` und `s3a2794-teil3-laden` im DE-Lauf (`ssh henemm-pruefen spec-run playwright.2794-s3a3.staging.config.ts …` ohne `--lang`) laufen / Then sind beide Specs grün.
  - Test: Staging-Lauf der beiden Specs nach Merge und Staging-Deploy, nachdem das Konto auf `en` gestellt wurde.

- **AC-4:** Given ein Test in `laden.spec` scheitert, während der Routen-Handler noch am Tor wartet / When das Aufräumen per `page.unrouteAll({ behavior: 'ignoreErrors' })` läuft / Then erscheint kein Zweitfehler „route.continue: Route is already handled!“, nur der eigentliche Fehler bleibt sichtbar.
  - Test: `laden.spec` mit absichtlich scheiterndem Test im Handler-Wartezustand zeigt im Bericht nur den Primärfehler.

## Definition of Done

- [ ] Spec freigegeben, Tests rot vor Umsetzung, dann grün
- [ ] Mutationsprobe: Setzen der Kontosprache im Setup entfernt bzw. `laufSprache` verfälscht färbt einen Test rot
- [ ] PR mit allen 6 CI-Checks grün, Merge, Staging-Lauf AC-3/AC-4 grün
- [ ] Issue #3671 mit Nachweis geschlossen

## Known Limitations

- Deutsch-feste Specs (`laden`, `zeilen`) bleiben unter `--lang en` rot; sie prüfen deutsche ACs. Kein Zweisprachig-Umbau.
- Out of Scope: Specs zweisprachig machen, Vorwert-Restore in den umschaltenden Specs, Produktcode.
- Parallele Läufe gegen dasselbe geteilte Konto können die Sprache weiter gegenseitig umschalten; der Setup heilt nur den Ausgangszustand.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Testinfrastruktur ohne Entscheidungsfläche; ADR-0104 (Sprache am Nutzer) bleibt unverändert.

## Changelog

- 2026-12-02: Initial spec created
