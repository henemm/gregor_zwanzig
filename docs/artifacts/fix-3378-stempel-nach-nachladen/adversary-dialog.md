# Adversary Dialog — fix-3378-stempel-nach-nachladen
Spec: docs/specs/modules/fix_3378_stempel_nach_nachladen.md
Datum: 2026-11-30

## Checkliste
- [x] **AC-1:** Given Speichern im Vergleich ergibt 412 und das Nachladen liefert 200 mit ETag, aber der Rumpf bricht ab, When der Nutzer weiter eingibt, Then trifft die Eingabe erneut auf 412, der Konflikt bleibt gemeldet und die fremde Ampel bleibt erhalten.
- [x] **AC-2:** Given „Nochmal speichern“ scheitert beim Nachladen (`retryConflict`) mit demselben Abbruch, Then gilt ebenfalls wieder der Stempel von vor dem GET (oder der Platzhalter, wenn es keinen gab).

## Dialog

### Runde 1
**Adversary:** Lauf der vier Testdateien (109 pass, 0 fail, Ausgabe docs/artifacts/fix-3378-stempel-nach-nachladen/adversary-test-output.txt). Mutationen per String-Ersetzung mit externer Sicherung im Scratchpad, jeweils per diff als identisch wiederhergestellt. M1 Aufruf im GET-Fehlerpfad von nachKonfliktLaden entfernt: rot (massstab_nachladen_bricht_im_rumpf_ab_3378), gefangen. M2 Aufruf im Auflösungs-Fehlerpfad entfernt: 7 rot, gefangen. M3 Aufruf im retryConflict-catch entfernt: rot, gefangen. M5 Platzhalter-Zweig (kein Stempel vor GET) zu "nichts tun": rot, gefangen. M6 dort discardEtag statt Platzhalter: rot, gefangen. M4 Aufruf im Teil-Fehlerpfad von retryConflict (nach den Wiederholungen, mit markiereKonflikt) entfernt: alle 109 grün, Mutation überlebt. M7 Wetter-GET-Fehlerpfad immer mit Platzhalter statt Stempel von vor dem GET: grün (semantisch gleichwertig, beide ergeben 412, kein Finding).
**Implementierer:** keine Rückmeldung zu M4 vorhanden.

### Runde 2
**Adversary:** Wirkungsort geprüft: Der Stempel wirkt in api.ts:146 (If-Match aus getKnownEtag); der Test für retryConflict und der Wetter-Test prüfen den Folge-PUT mit 412 am echten Fake-Server, nicht nur die Registry. Die Zeile saveStatusStore.svelte.ts:383 wurde durch den Helfer umgebaut (vorher setKnownEtag/Platzhalter), ihr Verhalten ist aber durch keinen Test bewacht: scheitert ein Wiederholungs-PUT nach erfolgreichem GET, darf der frische GET-Stempel nicht gelten, sonst geht die nächste Eingabe aus einem veralteten Reiter mit 200 durch (AC-2-Geist, gleiche Fehlerklasse). Finding F001.

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:383
  Description: Im Teil-Fehlerpfad von retryConflict (GET ok, Wiederholungs-PUT scheitert) wird der Stempel per legeStempelZurueck zurückgelegt. Dieser umgebaute Aufruf ist durch keinen Test bewacht; Entfernen lässt alle 109 Tests grün.
  Spec requirement: AC-2 — nach gescheitertem Nachladen in „Nochmal speichern“ gilt wieder der Stempel von vor dem GET
  Conflict: Schutzmaßnahme ohne Test; eine Regression würde unbemerkt die fremde Ampel überschreiben lassen.
  Remediation: Test in saveStatusConflictRetry.test.ts: GET ok, Wiederholungs-PUT scheitert (z. B. 412 durch erneute Fremdänderung oder 500), danach getKnownEtag gleich Stempel von vor dem GET und nächster PUT = 412.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:148
  Evidence: GET-Fehler (auch Rumpfabbruch) legt den Stempel von vor dem GET zurück; M1 rot, Folge-PUT 412.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:357
  Evidence: retryConflict-catch legt Stempel zurück, Platzhalter bei fehlendem Stempel (etagRegistry.ts:231); M3, M5, M6 rot.
  Status: CONFIRMED

Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:148
Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:357
Code reference: frontend/src/lib/stores/saveStatusStore.svelte.ts:383
Code reference: frontend/src/lib/etagRegistry.ts:231

## Herkunft der Vorbedingungen

Vorbedingungen (412 durch Fremdänderung, abgebrochener Rumpf) stammen aus dem Fake-Trip-Server der Tests (fakeTripServer.ts, echtes Fetch mit ReadableStream-Fehler), nicht aus Mocks der eigenen Annahme.

## Verdict
**BROKEN**

## Geprüfte Dateien

- sha256:6c7e5d0b500cc278ac948219dcd12e846699dba0fe43379db83929d973952aeb  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- sha256:9aa3699205613414863fdb4901aea5b5b41535e79d7c6acc613506e0ad87ed5c  frontend/src/lib/etagRegistry.ts
- sha256:2e812996fb92d2404321f5ddd60e1698e8b8c6e85f838b13a359dca347867ab2  frontend/src/lib/stores/saveStatusStore.svelte.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:6b7f28a68bf3ab7aef138133dd1f70b63d801d58  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- blob:e5232e37f3c7617af3afd65c0f0a116bd90cb4af  frontend/src/lib/etagRegistry.ts
- blob:19963adbb8eee1a9583f74b95ced4abc1a21cd20  frontend/src/lib/stores/saveStatusStore.svelte.ts
