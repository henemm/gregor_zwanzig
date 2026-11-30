# Adversary Dialog — fix-3378-stempel-nach-nachladen
Spec: docs/specs/modules/fix_3378_stempel_nach_nachladen.md
Datum: 2026-11-30 21:20

## Checkliste
- [x] **AC-1:** Given Speichern im Vergleich ergibt 412 und das Nachladen liefert 200 mit ETag, aber der Rumpf bricht ab, When der Nutzer weiter eingibt, Then trifft die Eingabe erneut auf 412, der Konflikt bleibt gemeldet und die fremde Ampel bleibt erhalten.
- [x] **AC-2:** Given „Nochmal speichern“ scheitert beim Nachladen (`retryConflict`) mit demselben Abbruch, Then gilt ebenfalls wieder der Stempel von vor dem GET (oder der Platzhalter, wenn es keinen gab).

## Dialog

### Runde 1
**Adversary:** Mutation 1: den Aufruf `legeStempelZurueck` im GET-Fehlerpfad von `nachKonfliktLaden` (wetterTabSpeicherung.ts) entfernt, Original per externer Sicherung. Ergebnis: Tests rot (71 fail), Mutation gefangen. Mutation 2: Aufruf im `retryConflict`-Fehlerpfad (saveStatusStore.svelte.ts) entfernt: zunächst kein Test rot, weil der retryConflict-Pfad ungetestet war (Finding F001, MEDIUM, spec_violation AC-2).
**Implementierer:** Test `retryConflict: 200 mit ETag, Rumpf bricht ab` in saveStatusConflictRetry.test.ts ergänzt; Mutation 2 jetzt gefangen (1 fail), am Stand origin/main rot.

### Runde 2
**Adversary:** Mutation 3: Platzhalter-Zweig in `legeStempelZurueck` (kein Stempel vor dem GET) durch "nichts tun" ersetzt: alle 88 Tests grün, Mutation überlebt (Finding F002, MEDIUM, edge_case, AC-2 Klammer „oder der Platzhalter“).
**Implementierer:** Einheitentest etagRegistryStempelZurueck3378.test.ts mit beiden Zweigen ergänzt; Mutation 3 jetzt gefangen (1 fail, 1 pass). Alle Originale wiederhergestellt, 88 + 2 Tests grün.

Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:148
Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:357
Code reference: frontend/src/lib/etagRegistry.ts:231

## Herkunft der Vorbedingungen

Vorbedingungen (412 durch Fremdänderung, abgebrochener Rumpf) stammen aus dem Fake-Trip-Server der Tests (fakeTripServer.ts, echtes Fetch-Verhalten mit ReadableStream-Fehler), nicht aus Mocks der eigenen Annahme.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:6c7e5d0b500cc278ac948219dcd12e846699dba0fe43379db83929d973952aeb  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- sha256:9aa3699205613414863fdb4901aea5b5b41535e79d7c6acc613506e0ad87ed5c  frontend/src/lib/etagRegistry.ts
- sha256:2e812996fb92d2404321f5ddd60e1698e8b8c6e85f838b13a359dca347867ab2  frontend/src/lib/stores/saveStatusStore.svelte.ts

## Prüfbasis

- base: 43431e244a243d4db37f70605f4da879eda04001
- blob:6b7f28a68bf3ab7aef138133dd1f70b63d801d58  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- blob:e5232e37f3c7617af3afd65c0f0a116bd90cb4af  frontend/src/lib/etagRegistry.ts
- blob:19963adbb8eee1a9583f74b95ced4abc1a21cd20  frontend/src/lib/stores/saveStatusStore.svelte.ts
