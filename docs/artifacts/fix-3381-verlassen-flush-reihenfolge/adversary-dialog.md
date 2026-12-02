# Adversary Dialog — fix-3381-verlassen-flush-reihenfolge
Spec: docs/specs/modules/fix_3381_verlassen_flush_reihenfolge.md
Datum: 2026-12-02 11:48

## Checkliste
- [x] **AC-1:** Given ein Schreibvorgang auf einen Trip ist unterwegs oder eingereiht, When der Verlassen-Flush (keepalive) für denselben Trip losgeht, Then startet er sofort, jeder danach eingereihte Schreibvorgang derselben Trip wartet auf ihn und übernimmt den von ihm hinterlassenen Stempel, sodass kein Schreibvorgang des Nutzers 412 bekommt und alle Eingaben auf dem Server stehen.
- [x] **AC-2:** Given kein Schreibvorgang ist offen, When der Verlassen-Flush losgeht, Then wird er unverändert sofort und ohne Warteschlange abgesetzt.
- [x] **AC-3:** Given zwei verschiedene Nutzer mit je eigenem Trip, When beide Flüsse laufen, Then schreibt jeder nur seinen eigenen Trip.

## Dialog

### Runde 1
**Adversary:** Diff gelesen, 26/26 Tests gruen (test-adversary-output.txt). Code reference: frontend/src/lib/api.ts:277-285 (ueberholt nur bei keepalive+PUT+Trip+offener Schlange; Flush ruft `run()` direkt, ohne Warteschlange; Barriere danach), frontend/src/lib/api.ts:250 (Stempel-Uebernahme), frontend/src/lib/etagRegistry.ts:197-219 (hatOffeneSchreibvorgaenge, haengeBarriereAn: Flush-Fehler verschluckt, Kette hinter Vorgaenger + Flush, Aufraeumen mit Identitaetspruefung). AC-1/2/3 durch Code und Tests belegt. Mutationen M1-M12 (String-Ersetzung, Sicherung im scratchpad/mut, Arbeitsbaum danach sauber): M1 keine Barriere 3 rot; M2 ueberholt=false 3 rot; M3 immer ueberholt 1 rot; M4 kein Stempel 3 rot; M5 Flush-Fehler propagiert 3 rot; M6 Barriere ignoriert Vorgaenger 2 rot; M7 kein Aufraeumen 1 rot; M8 Aufraeumen ohne Identitaet 1 rot; M10 globaler Schluessel 3 rot; M11 hatOffene immer true 4 rot; M12 Fehlerzweig 4 rot. M9 (Flush wird in die Warteschlange eingereiht, wartet also auf den Vorgaenger) bleibt 26/26 GRUEN.
**Implementierer:** (Cloud-Vorlauf: F001/F002 geschlossen)

### Runde 2
**Adversary:** Nachbohren zu M9: Einreihen des Flush hinter einen haengenden Vorgaenger verletzt AC-1 "startet sofort" und waere beim Seitenverlassen wirkungslos; kein Test prueft den Startzeitpunkt vor Abschluss des Vorgaengers. Finding F-ADV1 (MEDIUM, Testluecke, Produktionscode korrekt). Weitere Kanten geprueft: Flush-Fehler blockiert Kette nicht (Test + M5), mehrere Trips (M10, Zwei-Nutzer-Test), Barriere-Kette zweier Flushes, Flush ohne Schlange raeumt auf (AC-2).
**Implementierer:** Test `AC-1 (F-ADV1)` in trip_verlassen_flush_barriere_3381.test.ts ergaenzt.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

### Runde 3
**Adversary:** Fix-Loop F-ADV1 nachgeprueft. Test gelesen: der Wrapper um das echte fetch des Fake-Servers haelt nur die ANTWORT des ersten PUT zurueck und merkt sich beim Eintreffen des keepalive-PUT, ob der erste schon geantwortet hat; nach 100 ms (Server-Latenz 40 ms) wird `flushAngekommenVorAntwort === true` und `ersterAntwortet === false` geprueft, danach freigegeben und der Serverstand `name === 'beim Verlassen'` geprueft. Kein Mock-Theater (echter Fake-Server, Beobachtung am fetch-Eintritt, Verhalten pruefend). Eigene Wiederholung M9 (api.ts:283 `serializedWrite || ueberholt`, Sicherung im scratchpad/mut/m9_api.ts): Original 27/27 gruen; mit M9 26 pass, 1 fail (der neue Test rot); Original zurueckkopiert, diff gegen Sicherung identisch, `git diff --stat -- frontend/src/lib/api.ts frontend/src/lib/etagRegistry.ts` leer. F-ADV1 geschlossen. Code references unveraendert: frontend/src/lib/api.ts:277-285, frontend/src/lib/etagRegistry.ts:197-219.
**Implementierer:** keine weiteren Punkte.

Finding:
  ID: F-ADV1
  Severity: MEDIUM (GESCHLOSSEN in Runde 3)
  Category: edge_case
  Code reference: frontend/src/lib/api.ts:283
  Description: `if (serializedWrite) return enqueueTripWrite(...)`; der Flush laeuft direkt. Mutation `serializedWrite || ueberholt` (Flush hinter Vorgaenger eingereiht) laesst alle 26 Tests gruen.
  Spec requirement: AC-1 — Flush startet sofort
  Conflict: Kein Test beweist, dass fetch des Flush beginnt, waehrend der Vorgaenger noch haengt.
  Remediation: Test: erster PUT haengt (fetch offen), Flush ausloesen, behaupten, dass fetch fuer den Flush schon aufgerufen wurde, bevor der erste PUT antwortet.

Confirmation: AC-1 — frontend/src/lib/api.ts:277 und frontend/src/lib/etagRegistry.ts:207 — Barriere + Stempel-Uebernahme, M1,M2,M4,M6 rot. CONFIRMED
Confirmation: AC-2 — frontend/src/lib/api.ts:277 — ohne offene Schlange ungereiht; AC-2-Test, M11 rot. CONFIRMED
Confirmation: AC-3 — frontend/src/lib/etagRegistry.ts:197 — Schluessel je Trip; M10 rot. CONFIRMED

VERDICT: VERIFIED (F-ADV1 in Runde 3 geschlossen: 27/27 gruen, M9 faengt der neue Test; alle Mutationen M1-M12 gefangen)

## Geprüfte Dateien

- sha256:e2824dfa87da9c59ed4d5a4a577e8b8e7e3a87f9569647d7be446a9d818e92fa  frontend/src/lib/api.ts

## Prüfbasis

- base: 10095394b082756b0cb45f520d634a9592be9f55
- blob:a416fedf5ba85cd7f725e0601c07e34edd15a891  frontend/src/lib/api.ts
