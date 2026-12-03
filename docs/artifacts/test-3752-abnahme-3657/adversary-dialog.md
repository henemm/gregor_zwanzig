# Adversary Dialog — test-3752-abnahme-3657
Spec: docs/specs/fast/test-3752-abnahme-3657.md
Datum: 2026-12-03 20:08

## Checkliste
- [x] **AC-1:** PROVEN (statisch). Sollwortlaute morgens/Abend-Schluss DE/EN byte-gleich Katalog (Node-Vergleich SOLL vs. hilfe.json: de true/true, en true/true); testid hilfe-briefing in frontend/src/routes/hilfe/+page.svelte:37; Verbot /Ortsvergleich|comparison/i in frontend/e2e/abnahme-3657.staging.spec.ts:52,133; html lang folgt Profilsprache (frontend/src/routes/+layout.server.ts:30, hooks.server.ts:47), Spec prueft lang explizit (Zeile 79).
- [x] **AC-2:** PROVEN (statisch). willkommen DE/EN === home.json onboarding.willkommen.text; testid onboarding-willkommen in EmptyKachel.svelte:26; Routen register/verify-email/staging-token/verify-email/login in internal/router/router.go:99,125,146; account/delete mit Passwort (internal/handler/auth.go:537ff) identisch zum Schwester-Spec onboarding-willkommen.staging.spec.ts; afterAll loescht (Zeile 110-122).
- [x] **AC-3:** PROVEN fuer den Teil ohne Staging: `playwright test --list -c playwright.abnahme-3657.staging.config.ts` = Total: 2 tests in 1 file; tsc --noEmit meldet keine Fehler in den beiden Dateien (nur bestehende TS7006 in src/routes/_design-system/einstelltabelle/beispieldaten.ts, nicht Teil des Diffs). Staging-Lauf DE/EN: offen, Phase 7.
- [x] **Side effects:** Config hat assertNotProdBaseURL (frontend/playwright.abnahme-3657.staging.config.ts:11); GZ_SVELTE_BASE=https://gregor20.henemm.com wirft beim --list (verifiziert). Keine Zugangsdaten in Config/Spec (grep leer, Zugang nur zur Laufzeit aus Umgebung). Nicht im CI: playwright.config.ts nutzt andere Config, ci.yml enthaelt abnahme-3657 nicht (0 Treffer), Vermessungsfilter schliesst *.staging.spec.ts aus.

## Dialog

### Runde 1
**Adversary:** Statische Pruefung gegen Katalog und Go-Routen, Mutations-Gegenprobe. Mutation M1 (DE hilfe.briefing.morgens: "dein Orte-Abo (Standard" -> "deinen Ortsvergleich (Standard") und M2 (EN willkommen: "locations subscriptions and reports" -> "comparisons and reports") per String-Ersetzung mit externer Sicherung im Scratchpad. Ergebnis: beide Literale (KURZ/SOLL.morgens bzw. SOLL.willkommen) stehen in der Spec, nicht mehr im mutierten Katalog => toContainText wuerde rot, ebenso ALTER_NAME-Regex. Katalog danach per diff identisch wiederhergestellt, git status ohne i18n-Aenderung. Der Staging-Lauf selbst ist hier nicht ausfuehrbar (Phase 7).
**Implementierer:** (nicht beteiligt, Adversary-Kontext isoliert)

### Runde 2
**Adversary:** Edge Cases. Finding F001 (LOW, edge_case): 
Code reference: frontend/e2e/abnahme-3657.staging.spec.ts:106. Schlaegt Bestaetigung/Login nach der Registrierung fehl, ist `registriert` true, aber gast.request nicht angemeldet; Loeschung liefert 401, expect in afterAll wirft, Wegwerf-Konto (gregor-test+...) bleibt auf Staging liegen. Gleiches Muster im Schwester-Spec, Staging-only, kein Prod-Risiko; Remediation: optional Loeschung ueber Admin/Fallback oder Hinweis. Weiter: Rate-Limit 5/h je IP, DE+EN = 2 Registrierungen, ok. Pages bleiben bei Fehlschlag offen, werden aber mit gast.close() in finally geschlossen. Sprachwahl scheitert laut statt still (lang-Assertion). Unabhaengig vom Alt-Wortlaut: Teilassertion KURZ ist Teilmenge von morgens (redundant, harmlos).
**Implementierer:** (nicht beteiligt)

Confirmation AC-1: 
Code reference: frontend/e2e/abnahme-3657.staging.spec.ts:124 — Status CONFIRMED (statisch).
Confirmation AC-2: 
Code reference: frontend/e2e/abnahme-3657.staging.spec.ts:137 — Status CONFIRMED (statisch).
Confirmation AC-3: 
Code reference: frontend/playwright.abnahme-3657.staging.config.ts:11 — --list 2 Tests, tsc ohne Fehler in den Dateien; Staging-Lauf offen bis Phase 7.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED
(Staging-Lauf DE/EN steht als Phase 7 aus; F001 LOW, nicht blockierend)

## Geprüfte Dateien

- sha256:b14d231ebefd1a0aba71e12ae16e6eba001698fc7762b548e10b112d9dd5b731  frontend/e2e/abnahme-3657.staging.spec.ts
- sha256:2f8a6f9f289063996f864fb24047d4e08117bd828e810ec45258a3b1fbfaf857  frontend/playwright.abnahme-3657.staging.config.ts

## Prüfbasis

- base: 01fa433dbd90513e1af307bacc7e688c33fd4e14
- blob:4ce6039f0732109bb97fdd15f124212da5a11669  frontend/e2e/abnahme-3657.staging.spec.ts
- blob:21a221120cc6e2d69bcfc81e2032692d4f4b3133  frontend/playwright.abnahme-3657.staging.config.ts
- fp:515cb4fcf4d71ca34cd70cc6be0e6903f9d0700084318e62ecc75dcb1d4cd099  frontend/e2e/abnahme-3657.staging.spec.ts
- fp:0298f697de6f3d1cf1d353795acb829f913cdfd33626b1ccb571d763c547d008  frontend/playwright.abnahme-3657.staging.config.ts

## Geprüfte Dateien

- sha256:b14d231ebefd1a0aba71e12ae16e6eba001698fc7762b548e10b112d9dd5b731  frontend/e2e/abnahme-3657.staging.spec.ts
- sha256:2f8a6f9f289063996f864fb24047d4e08117bd828e810ec45258a3b1fbfaf857  frontend/playwright.abnahme-3657.staging.config.ts

## Prüfbasis

- base: 01fa433dbd90513e1af307bacc7e688c33fd4e14
- blob:4ce6039f0732109bb97fdd15f124212da5a11669  frontend/e2e/abnahme-3657.staging.spec.ts
- blob:21a221120cc6e2d69bcfc81e2032692d4f4b3133  frontend/playwright.abnahme-3657.staging.config.ts
- fp:515cb4fcf4d71ca34cd70cc6be0e6903f9d0700084318e62ecc75dcb1d4cd099  frontend/e2e/abnahme-3657.staging.spec.ts
- fp:0298f697de6f3d1cf1d353795acb829f913cdfd33626b1ccb571d763c547d008  frontend/playwright.abnahme-3657.staging.config.ts

## Geprüfte Dateien

- sha256:b14d231ebefd1a0aba71e12ae16e6eba001698fc7762b548e10b112d9dd5b731  frontend/e2e/abnahme-3657.staging.spec.ts
- sha256:2f8a6f9f289063996f864fb24047d4e08117bd828e810ec45258a3b1fbfaf857  frontend/playwright.abnahme-3657.staging.config.ts

## Prüfbasis

- base: 01fa433dbd90513e1af307bacc7e688c33fd4e14
- blob:4ce6039f0732109bb97fdd15f124212da5a11669  frontend/e2e/abnahme-3657.staging.spec.ts
- blob:21a221120cc6e2d69bcfc81e2032692d4f4b3133  frontend/playwright.abnahme-3657.staging.config.ts
- fp:515cb4fcf4d71ca34cd70cc6be0e6903f9d0700084318e62ecc75dcb1d4cd099  frontend/e2e/abnahme-3657.staging.spec.ts
- fp:0298f697de6f3d1cf1d353795acb829f913cdfd33626b1ccb571d763c547d008  frontend/playwright.abnahme-3657.staging.config.ts
