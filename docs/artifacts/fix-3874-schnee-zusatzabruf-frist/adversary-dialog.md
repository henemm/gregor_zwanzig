# Adversary Dialog — fix-3874-schnee-zusatzabruf-frist
Spec: docs/specs/modules/fix_3874_schnee_zusatzabruf_frist.md
Datum: 2026-12-16 19:30

## Checkliste
- [x] **Input:** Vorhersageabruf für einen Ort im Alpenraum mit aktivierter Schneeanreicherung.
- [x] **Output:** Vorhersage mit Schneehöhe, wenn der Dienst antwortet; sonst ohne Schneehöhe, nach höchstens 12 s für den Zusatzabruf.
- [x] **Side effects:** Pausenzustand im Prozess (60 s nach Ausfall); Journalzeile `snowgrid` / `unavailable` bei Ausfall und bei übersprungenem Abruf.
- [x] **AC-1:** Given der Schneedienst hängt und ein Ort im Alpenraum wird abgefragt / When die Vorhersage geholt wird / Then kommt sie ohne Schneehöhe zurück und der Zusatzabruf kostet höchstens 12 s (Budget 5 s; Verbinden und Lesen zählen getrennt, schnelle 503 enden nach rund 8 s).
- [x] **AC-2:** Given der Schneedienst ist gerade ausgefallen / When innerhalb von 60 s ein zweiter Ort abgefragt wird / Then wird der Dienst gar nicht mehr angefragt und die Vorhersage kommt ohne Wartezeit.
- [x] **AC-3:** Given die Pause von 60 s ist abgelaufen / When ein Ort abgefragt wird und der Dienst wieder antwortet / Then steht die Schneehöhe wieder in der Vorhersage und die Pause ist gelöscht.
- [x] **AC-4:** Given der Dienst antwortet mit 429 oder einem anderen 4xx-Fehler / When ein Abruf scheitert / Then entsteht keine Pause; bei 5xx, Zeitüberschreitung oder Verbindungsfehler entsteht sie.
- [x] **AC-5:** Given ein Abruf wird wegen der Pause übersprungen / When das Journal gelesen wird / Then steht dort `snowgrid` mit Ergebnis `unavailable` und einem eigenen erkennbaren Detail, nie `self_throttled`.
- [x] **AC-6:** Given die GeoSphere-Grundvorhersage (`fetch_combined`) läuft / When eine Pause aktiv ist oder ihre eigene Frist verbraucht wird / Then behält sie die 180-s-Serienfrist, beachtet die Pause nicht und setzt sie auch nicht.
- [x] **AC-7:** Given der Schneedienst ist gesund / When ein Ort im Alpenraum abgefragt wird / Then erscheint die Schneehöhe wie bisher in der Vorhersage.
- [x] **AC-8:** Given das Staging-Prüfwerkzeug wartet auf eine Antwort, die länger als 60 s, aber innerhalb der Server-Grenze von 300 s braucht / When es die Antwort abwartet / Then meldet es keinen Fehler.

## Dialog

Prüfer: implementation-validator (eigener Kontext, 2 Runden, Risiko hoch). Mutationen gemessen, per Sicherungskopie zurückgespielt (sha256 OK; zusätzlich vom Orchestrator per cmp gegen eine eigene Kopie bestätigt).

### Runde 1
**Adversary:** Angriff auf alle 11 Punkte, 18 Mutationen. Eigener Testlauf: 25 passed; Nachbardateien: 49 passed, 1 xfailed, 3 deselected.
**Implementierer:** Beweise je Punkt:
- Input: `_enrich_snow` ruft `fetch_snowgrid_zusatz`; Rückstellung auf `fetch_snowgrid` (M7) macht den AC-1-Test rot.
- AC-1: Frist zur Aufrufzeit gebildet; M1 (180 s) und M12 (ohne Frist) gefangen.
- AC-2: Pause ohne Netzabruf; M3, M5, M11, M14, M16 gefangen.
- AC-3: M6 (Erfolg löscht Pause nicht) gefangen.
- AC-4: M4 und M13 (Pause auch bei 4xx) gefangen.
- AC-5: M8 (Detail fehlt) und M17 (`self_throttled`) gefangen.
- AC-6: M10 (`fetch_combined` nutzt den Zusatzweg) gefangen.
- AC-7: Test grün; M18 (Wasseräquivalent verloren) von tests/test_geosphere.py::test_fetch_combined gefangen, nicht von den beiden Pflichtdateien.
- AC-8: M9 (330 auf 60 s) gefangen. M2 (Pause 0 s) von test_ac1_ac2_produktionswerte gefangen.

Code reference: src/providers/geosphere.py:464
Code reference: src/providers/openmeteo.py:545
Code reference: .claude/tools/staging_befehl_pruefen.py:412

### Runde 2
**Adversary:** Nahtstellen: Wirkung am Nutzerweg, Testschwächen, Parse-Fehler (nur gelesen, verhält sich wie Bestand), Nebenläufigkeit (nur gelesen, Sperre nicht per Mutation geprüft), Rückwärtskompatibilität von `fetch_snowgrid`. Finding F001 (LOW, edge_case): M15, Pausenpfad wirft statt `(None, None)` zurückzugeben, überlebt, weil `_enrich_snow` jede Ausnahme verschluckt.
**Implementierer:** F001 nach dem Verdict geschlossen durch `test_ac2_pause_liefert_leere_werte_statt_einer_ausnahme`. Gegenprobe M15 vom Developer Agent gemessen (nicht vom Prüfer wiederholt): 1 failed, 20 passed; nach Rückspielung 21 passed. App-Code seit der Prüfung unverändert (cmp).

## Herkunft der Vorbedingungen

Die Ausfälle (Schweigen, 429, 400, 404, 500, 503, Verbindungsfehler) erzeugen echte lokale Testserver, keine Mocks. Frist und Pause sind in Einzeltests verkürzt, die Produktionswerte 5 s und 60 s prüft test_ac1_ac2_produktionswerte.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:020242435226575c862c052f90caa865302c4ad4c4e09c23b47f9e48d8c55b78  .claude/tools/staging_befehl_pruefen.py
- sha256:7995d4bc57d48b893eb9135f053487d042c132cb029a2cb5c3507b6054db58c6  src/providers/geosphere.py
- sha256:3b3ee276fa92b6ad1ca3954af8446da3c8f092e6b8a132c82e15b8c67ec55f05  src/providers/openmeteo.py

## Prüfbasis

- base: 10f05f7b13fa3fe7918176334537f9e5a2ca31e4
- blob:06234840fe420dd96a9713edf6fe14ab7b1fe07d  .claude/tools/staging_befehl_pruefen.py
- blob:0d748499db038a66997085cda5d1b053a6608471  src/providers/geosphere.py
- blob:e8c316dab914637594d29b85091977c311d7d645  src/providers/openmeteo.py
- fp:177ba67a3c2c6e77622dfccca02d57a3ecab1eab4861b89b7f6e29c511461496  .claude/tools/staging_befehl_pruefen.py
- fp:feb30b7b9e937a515adc68ddde8799a46b5b2eb4d490cf137aea42a78a479be7  src/providers/geosphere.py
- fp:6373c7d6019ea7bcb98f21177576f7e590ea683cc9033716d9e8ca793d41e023  src/providers/openmeteo.py
