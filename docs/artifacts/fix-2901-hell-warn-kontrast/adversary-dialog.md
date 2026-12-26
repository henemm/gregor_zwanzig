# Adversary Dialog — fix-2901-hell-warn-kontrast
Spec: docs/specs/fast/fix-2901-hell-warn-kontrast.md
Datum: 2026-12-26 07:19

## Checkliste
- [x] **AC-1:** Given der Hellmodus, When eine Pill mit `tone="warn"` auf `--g-paper` oder `--g-card` dargestellt wird, Then hat ihre Schrift mindestens 4,5:1 Kontrast und der Kontrasttest führt keinen Bekannt-Eintrag mehr. — Beleg: AC-1 (BEKANNT leer)
- [x] **AC-2:** Given Hell- oder Dunkelmodus, When ein Toast mit `kind="warn"` (und jeder andere kind) angezeigt wird, Then hat die Schrift auf der Toast-Fläche mindestens 4,5:1 Kontrast. — Beleg: opacity 0.85 -> 0.7: 4 Tests rot; -> 0.5: 7 rot
- [x] **AC-3:** Given Hell- oder Dunkelmodus, When der AvatarStack Nutzer ohne eigene Farbe zeigt, Then haben die Initialen auf jeder Standard-Pastellfläche mindestens 4,5:1 Kontrast. — Beleg: AC-3 und Dunkel-Tests auf rebastem Stand gruen
- [x] **AC-4:** Given der Dunkelmodus, When Pill warn, Toast und AvatarStack dargestellt werden, Then bleiben alle bisherigen Dunkel-Kontrasttests grün (keine Verschlechterung im Dunklen). — Beleg: Lauf *kontrast*: 310 pass, 0 fail

## Dialog

### Runde 1
**Adversary:** Test misst Hinweiszeile effektiv (Schrift mit Deckkraft aus Toast.svelte ueber Toast-Flaeche gemischt, 4 kinds x hell/dunkel). Lauf *kontrast*: 310 pass, 0 fail. Mutation opacity 0.85 -> 0.7: 4 Tests rot; -> 0.5: 7 rot; -> 0.8: gruen (real >=4,5, kein Fehler). Original per cmp und git diff --quiet identisch.
**Implementierer:** Korrektur 800ef039c (opacity 0.85, Test erweitert) bestaetigt.

### Runde 2
**Adversary:** Zweite Mutation (Leerzeichen/Format am Opacity-Attribut, 0.6) wird vom Parser weiterhin erkannt: 6 rot. Messaufbau-Test schlaegt an, falls Hinweis-div nicht gefunden. AC-1 (BEKANNT leer), AC-3 und Dunkel-Tests auf rebastem Stand gruen. Keine ungefangene Mutation.
**Implementierer:** Keine weiteren Punkte.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

Code reference: frontend/playwright.2901-warn-kontrast.staging.config.ts:1
Code reference: frontend/src/lib/components/mobile/Toast.svelte:60
Code reference: frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts:101

VERDICT: VERIFIED
Tests 310 pass, 0 fail; Mutationen 0.7/0.5 rot, Original wiederhergestellt; 4/4 ACs belegt.

## Geprüfte Dateien

- sha256:0e8e64f02591f2b3233b28c927843eff7f2adcde6830945b2471c5795041d63b  frontend/playwright.2901-warn-kontrast.staging.config.ts
- sha256:408e5ec3c8512f5916ef7d86b31c9b3bfb2977d89cfb20d2eb38e2cee5ca93df  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- sha256:1a694d104cf4b1f58ed6de6f71c333e3e3507224a6b608c1044b5ee5ca170971  frontend/src/lib/components/mobile/Toast.svelte

## Prüfbasis

- base: 7b34131e97a1c3857889a4a82a3b2762eaeb5050
- blob:8e02f5b10ea2baad543788a5a3414517687b4665  frontend/playwright.2901-warn-kontrast.staging.config.ts
- blob:42a1e109ba166663b431d6be103e650d46a658c9  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- blob:e52e01c936de7250fe1ff0ceab10a937e8fc6941  frontend/src/lib/components/mobile/Toast.svelte
- fp:75cd292d9dff0b7a6d101c083fb5e2a57c49aa25da58a09eddc20172bbde0096  frontend/playwright.2901-warn-kontrast.staging.config.ts
- fp:9387fbfe2933d7f34acb9455201cf35a4cb8d46df25a389924df1fe47f7eb14c  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- fp:eca87ae8b0c8b5cfd77c28bf112b58e776453ae30b9473b8fe0892b128b80c97  frontend/src/lib/components/mobile/Toast.svelte

## Geprüfte Dateien

- sha256:0e8e64f02591f2b3233b28c927843eff7f2adcde6830945b2471c5795041d63b  frontend/playwright.2901-warn-kontrast.staging.config.ts
- sha256:408e5ec3c8512f5916ef7d86b31c9b3bfb2977d89cfb20d2eb38e2cee5ca93df  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- sha256:1a694d104cf4b1f58ed6de6f71c333e3e3507224a6b608c1044b5ee5ca170971  frontend/src/lib/components/mobile/Toast.svelte

## Prüfbasis

- base: 7b34131e97a1c3857889a4a82a3b2762eaeb5050
- blob:8e02f5b10ea2baad543788a5a3414517687b4665  frontend/playwright.2901-warn-kontrast.staging.config.ts
- blob:42a1e109ba166663b431d6be103e650d46a658c9  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- blob:e52e01c936de7250fe1ff0ceab10a937e8fc6941  frontend/src/lib/components/mobile/Toast.svelte
- fp:75cd292d9dff0b7a6d101c083fb5e2a57c49aa25da58a09eddc20172bbde0096  frontend/playwright.2901-warn-kontrast.staging.config.ts
- fp:9387fbfe2933d7f34acb9455201cf35a4cb8d46df25a389924df1fe47f7eb14c  frontend/src/lib/__tests__/toast_avatar_kontrast.test.ts
- fp:eca87ae8b0c8b5cfd77c28bf112b58e776453ae30b9473b8fe0892b128b80c97  frontend/src/lib/components/mobile/Toast.svelte
