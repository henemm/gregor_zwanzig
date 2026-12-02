# Context: fix-3671-kontosprache (Issue #3671)

## Request Summary

Staging-Specs `s3a2794-teil3-laden` (4/4) und `s3a2794-teil3-zeilen` (2/2) sind rot, weil die
Oberfläche des Setup-Kontos englisch ist, die Specs aber deutsche Texte erwarten. Am 2026-12-02 vom
iMac per `ssh henemm-pruefen spec-run playwright.2794-s3a3.staging.config.ts …` (ohne `--lang`)
nachgestellt: „Weather“ statt „Wetter“, „Precipitation & thunderstorms“ statt „Niederschlag & Gewitter“,
englische Fehlermeldung statt deutscher.

## Root Cause

Die Sprache ist am Nutzer gespeichert (ADR-0104, `PUT /api/auth/profile {language}`), also
dauerhafter Zustand des geteilten Staging-Kontos (`GZ_AUTH_USER`). Mehrere Specs schalten sie um
(`s3a2794-teil3-englisch`, `hub-kebab-rueckfragen`, `s2999-datumfeld-tag-31`, `kind-required-3444`,
`s3a2794-teil4b-staging`, `s3b2795-zustellung-englisch`, `s3a2794-hub-reiter-wetter-zustellung`) und
setzen sie nur im `finally` zurück. Wird ein Lauf abgebrochen (Timeout, SSH-Abbruch, Kill) oder liest
eine Spec den Vorwert, während das Konto schon auf `en` steht (`hub-kebab-rueckfragen` stellt
„vorher“ wieder her), bleibt das Konto dauerhaft auf `en`. Nichts setzt den Ausgangszustand zurück:
der gemeinsame Setup-Schritt `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` meldet nur an.

`spec-run --lang en` (henemm-infra `scripts/imac-pruefzugang.py`, `verb_spec_run`) setzt
`RUNLANG=en` und tauscht `GZ_AUTH_*` gegen das EN-Konto (`GZ_E2E_EN_*`); ohne `--lang` bleibt
`RUNLANG` ungesetzt (= de). `RUNLANG` wird im Frontend-Testcode bisher nirgends gelesen.

Nebenfehler `route.continue: Route is already handled!` (laden.spec.ts, erster Test): Folgefehler.
Scheitert eine Erwartung, während der Routen-Handler noch am Tor wartet, gibt `finally` das Tor
frei und entfernt die Route; der Handler ruft danach `route.continue()` auf eine bereits
abgeräumte Route. Lösung: `page.unrouteAll({ behavior: 'ignoreErrors' })` im `finally`.

## Related Files

- `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` — gemeinsamer Login-Schritt für 21 Staging-Configs
- `frontend/e2e/s3a2794-teil3-laden.spec.ts` — Routen-Aufräumen
- `frontend/e2e/s3a2794-teil3-zeilen.spec.ts` — nur Betroffener, keine Änderung nötig
- `frontend/e2e/stagingZugang.ts` — `ausUmgebung`
- `internal/handler/profile*.go` — PUT ist Teil-Update (Merge), `language` allein ist erlaubt

## Existing Patterns

- Sprache per `page.request.put('/api/auth/profile', { data: { language } })` (viele Specs)
- `hub-kebab-rueckfragen.staging.spec.ts:297` liest Vorwert per GET und stellt ihn wieder her

## Dependencies / Dependents

Alle 21 Configs mit Setup-Projekt `fix-1895-modus-rueckbau.staging.setup.ts` profitieren: jeder
Lauf startet mit Kontosprache = Laufsprache (`RUNLANG` en → `en`, sonst `de`).

## Risks

- Unter `--lang en` setzt der Setup das EN-Konto auf `en` — das ist dessen Sollzustand.
- Deutsch-feste Specs (laden, zeilen) bleiben unter `--lang en` rot; sie prüfen deutsche ACs
  (AC-9, AC-15), die englische Seite deckt `s3a2794-teil3-englisch` (AC-41). Kein Zweisprachig-Umbau.
- Nur Testcode; kein Produktcode, kein Deploy-Risiko für Nutzer.

## Analysis

**Type:** Bugfix (Testinfrastruktur, kein Produktcode). Ursache am 2026-12-02 auf Staging nachgestellt
(zeilen 2/2 rot, laden 4/4 rot, je mit englischem Text), siehe Root Cause oben.

### Affected Files

| Datei | Change | Grund |
|---|---|---|
| `frontend/e2e/kontosprache.ts` | CREATE | reine Helfer: `laufSprache(env)` (RUNLANG en → `en`, sonst `de`) und `setzeKontosprache(api, sprache)` (PUT, danach GET-Kontrolle, sonst Abbruch mit Klartext) |
| `frontend/e2e/kontosprache.test.ts` | CREATE | node:test mit Klartext-Umgebungen und aufzeichnender API-Attrappe (Muster `pruefkontoZugang.test.ts`) |
| `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` | MODIFY | nach Login Kontosprache = Laufsprache setzen, bevor `storageState` geschrieben wird |
| `frontend/e2e/s3a2794-teil3-laden.spec.ts` | MODIFY | `finally`: `page.unrouteAll({ behavior: 'ignoreErrors' })` statt `unroute`, damit ein wartender Handler keinen Zweitfehler wirft |

Scope ~70 LoC, 4 Dateien. Risiko niedrig/mittel: der Setup-Schritt ist Teil von 21 Staging-Configs, ändert aber nur den Ausgangszustand des jeweiligen Kontos auf den Sollwert.

### Technical Approach

Zentral im gemeinsamen Setup heilen statt in jeder umschaltenden Spec: jeder Lauf beginnt mit
definierter Kontosprache, egal was ein abgebrochener Vorlauf hinterlassen hat. Laufsprache aus
`RUNLANG` (gesetzt von `spec-run --lang en`). Die Spec-Texte bleiben deutsch (AC-9/AC-15 sind
deutsche ACs; Englisch deckt AC-41 im englisch-Spec).

Verworfen: Specs zweisprachig machen (größer, ändert AC-Zuschnitt, heilt den Kontozustand für
andere Reihen nicht); jede umschaltende Spec auf Vorwert-Restore umstellen (heilt keine Abbrüche).

### Nachweis

RED: `kontosprache.test.ts` (Helfer fehlt). Nutzersicht-RED: Staging-Lauf zeilen/laden rot (oben).
GREEN-Abnahme: nach Merge+Staging-Deploy `spec-run playwright.2794-s3a3.staging.config.ts
e2e/s3a2794-teil3-zeilen.spec.ts e2e/s3a2794-teil3-laden.spec.ts` grün, obwohl das Konto vorher auf
`en` stand.

### Open Questions

Keine.
