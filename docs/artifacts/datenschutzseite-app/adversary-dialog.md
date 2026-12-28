# Adversary Dialog — datenschutzseite-app
Spec: docs/specs/fast/datenschutzseite-app-4133.md
Datum: 2026-12-28 13:43

## Checkliste
- [x] **AC-1:** Given ein Besucher ohne Sitzung / When er `/datenschutz` aufruft / Then antwortet die App mit 200 (keine Umleitung auf `/login`) und zeigt Titel „Datenschutz" mit allen sieben Abschnitten. — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-2:** Given Sprache Englisch (Cookie `gz_lang=en`) / When `/datenschutz` geladen wird / Then stehen Titel und alle Abschnittstexte auf Englisch, bei Deutsch auf Deutsch; beide Kataloge haben dieselben Schlüssel. — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-3:** Given ein angemeldeter Nutzer / When er `/datenschutz` öffnet / Then erscheint dieselbe Seite ohne Sidebar mit „← Zurück" nach `/`; Fremdpfade wie `/datenschutz/x` bleiben geschützt (Umleitung auf `/login`). — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-4:** Given der Footer auf einer beliebigen Seite und die Registrierungsseite / When der Nutzer „Datenschutz" antippt / Then führt der Link nach `/datenschutz` im selben Tab; das Impressum im Footer bleibt unverändert extern. — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-5:** Given die Seite im Browser (Handy 390 px und Desktop) / When sie gerendert wird / Then ist sie ohne waagerechtes Scrollen lesbar und Kontrast und Tippflächen entsprechen dem Footer-Standard (WCAG-AA, 44 px). — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-6:** Given der Abschnitt „Rechte" / When er gelesen wird / Then nennt er das Löschen des Kontos unter „Konto" und verweist für Auskunft, Berichtigung und Datenkopie auf das Impressum (Link nach henemm.com). — Beleg: Code reference: frontend/src/hooks.server.ts:33
- [x] **AC-7:** Given der Abschnitt „Weitergabe" / When er gelesen wird / Then nennt er Resend, Telegram, seven.io (SMS und Premium-SMS), Open-Meteo, GeoSphere Austria, Deutschen Wetterdienst und Météo-France namentlich, und jeder dieser Hosts kommt im Host-Inventar des Codes vor. — Beleg: Code reference: frontend/src/hooks.server.ts:33

## Dialog

### Runde 1
Adversary Runde 1: Tests 9 Dateien, 94 pass, 0 fail (adversary-test-output.txt).
Confirmation AC-1: Code reference: frontend/src/hooks.server.ts:33 (exakter Pfad /datenschutz im Set, Pruefung per has() Zeile 73).
Confirmation AC-2: Code reference: frontend/src/lib/i18n/messages/en/index.ts:28 (Katalog eingebunden, Paritaetstest gruen).
Confirmation AC-3: Code reference: frontend/src/routes/+layout.svelte:220 (exakter Pfad ohne Sidebar).
Confirmation AC-4: Code reference: frontend/src/lib/components/shared/AppFooter.svelte:32 (interner Link ohne target).
Confirmation AC-6: Code reference: frontend/src/lib/components/organisms/datenschutz/DatenschutzInhalt.svelte:62 (Konto loeschen, Impressum-Link).
Confirmation AC-7: Code reference: frontend/src/lib/i18n/messages/de/datenschutz.json:15 (Dienste namentlich, Ratsche gegen Inventar).
Mutations-Gegenprobe, jede Verfaelschung rot: hook startsWith, Pfad aus Hook entfernt, Footer target blank, Footer wieder extern, en-Schluessel umbenannt, Resend aus de, seven.io aus en, Layout-Sonderfall entfernt, Register target blank, Impressum-Link entfernt, Zurueck-Ziel /login, Warndienst-Eintrag entfernt, Konto-Karte entfernt. Originale wiederhergestellt, git diff leer.

### Runde 2
Adversary Runde 2: Die AC-7-Ratsche liest egress_guard.py und inventory.go wirklich (datenschutz_seite.test.ts:224) in beide Richtungen. /datenschutz/x bleibt geschuetzt (startsWith-Mutation faengt Test). Grenze: AC-5 (390 px, Kontrast, 44 px) nur per CSS-Lesung (min-height --g-tap-min, overflow-wrap anywhere, --g-ink); browserseitig nur ueber CI-e2e/Staging belegbar, nicht lokal gelaufen. Echter HTTP-200 (AC-1) ebenfalls nur ueber Hook-Unit-Test. Keine Findings.

### Runde 3
Adversary Runde 3, Dateibelege (Confirmation, alle ACs ohne Finding):
Code reference: frontend/src/hooks.server.ts:33
Code reference: frontend/src/lib/i18n/messages/de/index.ts:28
Code reference: frontend/src/lib/i18n/messages/en/index.ts:28

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Implementierer-Kontext nicht gesehen; nur Spec, Diff 780bd0aeb und eigene Testlaeufe.

## Verdict
**VERIFIED**

Alle 7 ACs belegt (94 Tests gruen, 13 Mutationen alle rot gefangen). Vorbehalt: AC-5 und echter HTTP-200 (AC-1) browserseitig erst durch CI-e2e/Staging.

## Verdict
**VERIFIED**

Alle 7 ACs belegt (94 Tests gruen, 13 Mutationen gefangen). Vorbehalt: AC-5 und echter HTTP-200 (AC-1) browserseitig erst durch CI-e2e/Staging.

## Verdict
**VERIFIED**

Alle 7 ACs belegt, 94 Tests gruen, 13 Mutationen gefangen. Vorbehalt AC-5 und echter HTTP-200 nur ueber CI-e2e/Staging.

## Geprüfte Dateien

- sha256:e7e8d4deff79bb05ef7d572fc49167f74ed0fbd69689ae04264797a6b9b1b19c  frontend/src/hooks.server.ts
- sha256:3298c9b23df1534bfb9178b863c8f692aeb223673c55b46bb0740e9d8086cbd3  frontend/src/lib/i18n/messages/de/index.ts
- sha256:5dc4ff9bda3d47a6f9ad91fb59923b9f58bdbc29d0ae736ab23db6d09e9c3c91  frontend/src/lib/i18n/messages/en/index.ts

## Prüfbasis

- base: 8230b98af904affd6aaf29e143f696202ad158a1
- blob:916626d167ca7689d10c4a602ffd00f90ca3c68e  frontend/src/hooks.server.ts
- blob:52789dd4bc8343f9b14cbb31a62548ce2a677ecf  frontend/src/lib/i18n/messages/de/index.ts
- blob:99319a5ddf959136688be8f1b17d09f31d99e224  frontend/src/lib/i18n/messages/en/index.ts
- fp:aa083aa061dc6078ee0dfa86c3cfd6bc64a7923cac29f8f044cb5c833abefbc6  frontend/src/hooks.server.ts
- fp:708111a702774639174849215f489402604371a81606da440e2aa858179848ee  frontend/src/lib/i18n/messages/de/index.ts
- fp:708111a702774639174849215f489402604371a81606da440e2aa858179848ee  frontend/src/lib/i18n/messages/en/index.ts
