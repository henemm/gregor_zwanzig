# Mini-Spec: test-3752-abnahme-3657

Issue #3752 (Sammelauftrag #3648). Staging-Abnahme für #3657 (Spec
`docs/specs/modules/feat_3657_orte_hilfe_willkommen.md`, PR #3750, main 01fa433db) einchecken,
danach Prod-Livegang von #3657. Reine Test-Ergänzung, kein Produktionscode.

## Was ändert sich
- Neu: `frontend/playwright.abnahme-3657.staging.config.ts` (nur Staging, `assertNotProdBaseURL`,
  ein Worker, Sprache per `RUNLANG=en`).
- Neu: `frontend/e2e/abnahme-3657.staging.spec.ts` (aus den geprüften Entwürfen
  `docs/artifacts/abnahme-3657-entwurf/` im Worktree `humming-puzzling-peach`):
  - registriert einen Wegwerf-Nutzer `gregor-test+<tag>@henemm.com` (Bestätigung über den
    Staging-Token-Testweg mit dem Prüfkonto), setzt dessen Kontosprache auf die Laufsprache,
  - prüft `/hilfe` → Abschnitt `hilfe-briefing` und `/` → Karte `onboarding-willkommen` gegen
    die Sollwortlaute der #3657-Spec (DE/EN),
  - löscht den Wegwerf-Nutzer am Ende.
- Danach: `spec-run` DE und `--lang en` über den Prüfzugang, `write-verdict` für den Ziel-Commit,
  Prod-Deploy, Selbsttest, #3657-Abschluss vermerken.

## Was darf sich nicht ändern
- Kein Produktionscode, keine Nutzertexte.
- Die Prüfung läuft nie gegen Produktion und nicht im PR-CI.
- Das geteilte Prüfkonto bleibt unverändert (keine Sprache, keine Daten); keine Mail wird ausgelöst.
- Keine Zugangsdaten in Config oder Spec (#2961), nur Laufzeit-Umgebung.

## Acceptance Criteria
**AC-1:** Given ein frisch registrierter Staging-Nutzer in Sprache DE bzw. EN, When er `/hilfe` öffnet, Then enthält der Abschnitt `hilfe-briefing` die Sollwortlaute „… dein Orte-Abo (Standard: 07:00 Uhr).“ / „… for your locations subscription (default: 07:00).“ samt Abend-Schlusssatz und weder „Ortsvergleich“ noch „comparison“.
**AC-2:** Given derselbe neue Nutzer mit `onboarding_pending`, When er die Startseite öffnet, Then zeigt die Willkommen-Karte den vollen Sollwortlaut von `onboarding.willkommen.text` (DE/EN) ohne alten Namen, und der Wegwerf-Nutzer ist nach dem Lauf gelöscht.
**AC-3:** Given die Prüfung, When sie ohne Zugangsdaten nur gesammelt und typgeprüft wird, Then findet Playwright 2 Tests und `tsc --noEmit` endet ohne Fehler; ein Lauf gegen Staging DE und EN ist grün.

## Manuelle Test-Schritte
1. `npx playwright test --list -c playwright.abnahme-3657.staging.config.ts` → 2 Tests.
2. `ssh henemm-pruefen spec-run playwright.abnahme-3657.staging.config.ts e2e/abnahme-3657.staging.spec.ts` (DE) und `--lang en` → grün.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] `frontend/e2e/abnahme-3657.staging.spec.ts`
