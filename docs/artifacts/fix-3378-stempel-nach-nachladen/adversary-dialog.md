# Adversary Dialog — fix-3378-stempel-nach-nachladen
Spec: docs/specs/modules/fix_3378_stempel_nach_nachladen.md
Datum: 2026-11-30

## Checkliste
- [x] **AC-1:** Given Speichern im Vergleich ergibt 412 und das Nachladen liefert 200 mit ETag, aber der Rumpf bricht ab, When der Nutzer weiter eingibt, Then trifft die Eingabe erneut auf 412, der Konflikt bleibt gemeldet und die fremde Ampel bleibt erhalten.
- [x] **AC-2:** Given „Nochmal speichern“ scheitert beim Nachladen (`retryConflict`) mit demselben Abbruch, Then gilt ebenfalls wieder der Stempel von vor dem GET (oder der Platzhalter, wenn es keinen gab).

## Dialog

### Runde 1
**Adversary:** Vorgängerrunde BROKEN: F001, die Zeile legeStempelZurueck im Teil-Fehlerpfad von retryConflict (saveStatusStore.svelte.ts:383) war ungetestet; M4 überlebte bei 109 Tests.
**Implementierer:** Zwei Tests in saveStatusConflictRetry.test.ts ergänzt (Wiederholungs-PUT mit 500 bzw. 412, danach Stempel von vor dem GET, Zustand conflict, nächster PUT 412).

### Runde 2
**Adversary:** Unabhängiger Lauf der vier Testdateien im Worktree: 111 pass, 0 fail (Ausgabe docs/artifacts/fix-3378-stempel-nach-nachladen/adversary-test-output.txt). Mutationen per String-Ersetzung mit Sicherung im Scratchpad, jeweils per cmp als identisch wiederhergestellt, git status danach unverändert.
- M4 (Zeile 383 entfernt, der Fall aus F001): 2 rot, gefangen. F001 behoben.
- M9 (Zeile 383 mit undefined statt Stempel): 2 rot, gefangen.
- M3 (Aufruf im retryConflict-catch, Zeile 357, entfernt): 1 rot.
- M1 (Aufruf im GET-Fehlerpfad von nachKonfliktLaden, wetterTabSpeicherung.ts:148, entfernt): 1 rot.
- M8 (Aufruf im Auflösungs-Fehlerpfad, :153, entfernt): 33 rot.
- M13 (Platzhalter in etagRegistry.ts:231 durch leeren String ersetzt): 1 rot.
- M10/M11/M12 (an Zeile 383 ein return angehängt; markiereKonflikt bzw. state = 'conflict' im Teil-Fehlerpfad entfernt): grün. Diese Zeilen sind unverändert aus dem Bestand (nicht im Diff gegen die Basis) und werden offenbar redundant schon in _ausfuehren gesetzt; kein Bestandteil von #3378, nur als Beobachtung vermerkt.
Wirkungsort: Die neuen Tests prüfen den Folge-PUT mit 412 am echten Fake-Server (If-Match aus getKnownEtag, api.ts:146), nicht nur die Registry.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:148
  Evidence: GET-Fehler (auch Rumpfabbruch) legt den Stempel von vor dem GET zurück; M1 rot, Folge-PUT 412.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:383
  Evidence: Teil-Fehlerpfad und catch (Zeile 357) legen den Stempel zurück, Platzhalter bei fehlendem Stempel (etagRegistry.ts:231); M3, M4, M9, M13 rot.
  Status: CONFIRMED

Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:148
Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:357
Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:383
Code reference: frontend/src/lib/etagRegistry.ts:231

## Herkunft der Vorbedingungen

Vorbedingungen (412 durch Fremdänderung, abgebrochener Rumpf, 500 im Wiederholungs-PUT) stammen aus dem Fake-Trip-Server der Tests (fakeTripServer.ts, echtes Fetch), nicht aus Mocks der eigenen Annahme.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:6c7e5d0b500cc278ac948219dcd12e846699dba0fe43379db83929d973952aeb  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- sha256:9aa3699205613414863fdb4901aea5b5b41535e79d7c6acc613506e0ad87ed5c  frontend/src/lib/etagRegistry.ts
- sha256:2e812996fb92d2404321f5ddd60e1698e8b8c6e85f838b13a359dca347867ab2  frontend/src/lib/stores/saveStatusStore.svelte.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:6b7f28a68bf3ab7aef138133dd1f70b63d801d58  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- blob:e5232e37f3c7617af3afd65c0f0a116bd90cb4af  frontend/src/lib/etagRegistry.ts
- blob:19963adbb8eee1a9583f74b95ced4abc1a21cd20  frontend/src/lib/stores/saveStatusStore.svelte.ts
