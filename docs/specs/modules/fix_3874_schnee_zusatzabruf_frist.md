---
entity_id: fix_3874_schnee_zusatzabruf_frist
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: implemented
workflow: fix-3874-schnee-zusatzabruf-frist
supersedes: []
version: "1.0"
tags: [geosphere, snowgrid, timeout, fail-soft, enrichment]
---

# Schneehöhen-Zusatzabruf: kurze Frist und Pause nach Ausfall (#3874)

## Approval

- [ ] Approved

## Purpose

Der Zusatzabruf der Schneehöhe (GeoSphere SNOWGRID) für Orte im Alpenraum bekommt eine eigene kurze Frist von 5 s und nach einem Dienstausfall eine Pause von 60 s. Bisher wartete jeder Ort bis zu 180 s auf einen hängenden Schneedienst, sodass Versände mit mehreren Alpen-Orten auf Staging minutenlang blockierten (Issue #3874, Refs #3869).

## Source

- **File:** `src/providers/geosphere.py`
- **Identifier:** `GeoSphereProvider.fetch_snowgrid_zusatz` (neu), innerer gemeinsamer Abruf von `fetch_snowgrid`, Pausenzustand auf Modulebene
- **Aufrufer:** `src/providers/openmeteo.py` `OpenMeteoProvider._enrich_snow`

## Estimated Scope

- **LoC:** ca. 70 App-Code (zusätzlich Testcode)
- **Files:** 6
- **Effort:** low

> **Schicht:** reiner Python-Core (`src/providers/`) plus ein Prüfwerkzeug unter `.claude/tools/`; kein Frontend, keine Go-API.
>
> **Querschnitt:**
> - Trip/Ortsvergleich-Teilung: nicht betroffen, der Abruf liegt im gemeinsamen Wetterabruf und wirkt für Trip und Ortsvergleich gleich; keine neue UI-Komponente.
> - Mandantentrennung: keine Nutzerdaten, der Pausenzustand hängt nur am Dienst, nicht am Nutzer.
> - Kanäle: Briefing-Inhalt ändert sich nur durch die (bei Ausfall) fehlende Schneehöhe, identisch für E-Mail, Telegram, SMS und Premium-SMS, weil der Wert vor dem Rendern in der Zeitreihe fehlt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `providers.http` (`capped_timeout_or_raise`, `stop_at_deadline`, `make_deadline_before_hook`) | module | geteilte Fristbausteine, bleiben unverändert |
| `providers.enrichment_health` (`log_enrichment_call`, `OUTCOME_UNAVAILABLE`, `PATH_SNOWGRID`) | module | Journalzeile für übersprungene und gescheiterte Abrufe |
| `providers.geosphere.GeoSphereProvider.fetch_combined` | function | behält 180-s-Serienfrist (siehe `fix_2302_s3_geosphere_zeitbudget.md`), liest und setzt die Pause nicht |
| `tests/tdd/test_provider_request_deadline.py` | test | Muster `_HangingServer` / `_geo_ruesten` |
| `scripts/check-gregor20.sh` (Prüfung 2e-e) | monitor | alarmiert nach Ausfalldauer über 48 h; deshalb `unavailable`, nicht `self_throttled` |

## Implementation Details

**`src/providers/geosphere.py`**

1. Konstanten `SNOWGRID_ZUSATZ_FRIST_SECONDS = 5.0` und `SNOWGRID_PAUSE_SECONDS = 60.0`. Beide werden zur Aufrufzeit aufgelöst (nicht als Default-Argument gebunden), damit Tests sie per Monkeypatch ändern können.
2. Pausenzustand auf Modulebene: Ablaufzeitpunkt auf `time.monotonic()`-Basis, geschützt durch `threading.Lock`; dazu `reset_snowgrid_pause()` für Tests.
3. Der bisherige Rumpf von `fetch_snowgrid` wird zu einem inneren Abruf, der zusätzlich den gefangenen Fehler zurückgibt. `fetch_snowgrid(lat, lon, *, deadline_at=None)` bleibt nach außen unverändert (Signatur, Rückgabe, Journalzeile).
4. Neue Methode `fetch_snowgrid_zusatz(lat, lon)`:
   - Pause aktiv: kein Netzabruf, Journalzeile `snowgrid` / `unavailable` mit eigenem, erkennbarem `detail` (z. B. `pause_nach_ausfall`), Rückgabe `(None, None)`.
   - Sonst: `deadline_at = time.monotonic() + SNOWGRID_ZUSATZ_FRIST_SECONDS`, Abruf über den inneren Abruf.
   - Ausfall im Sinne der Pause: `httpx.TimeoutException`, `httpx.RequestError` (Verbindungsfehler), `HTTPStatusError` mit Status 5xx, `ProviderRequestError` (Zeitbudget erschöpft). Folge: Pause für 60 s starten.
   - `HTTPStatusError` mit 429 oder anderem 4xx: keine Pause (kein Dienstausfall).
   - Erfolg: Pause löschen.
5. Die Pause wird ausschließlich auf dem Zusatzweg gelesen und gesetzt. Grund: In `fetch_combined` kann eine langsame Grundvorhersage die Serienfrist verbrauchen; dann wirft schon der Kopf-Check `ProviderRequestError`, ohne dass der Schneedienst gefragt wurde. Eine dort gesetzte Pause wäre falsch.

**`src/providers/openmeteo.py`**: `_enrich_snow` ruft `GeoSphereProvider().fetch_snowgrid_zusatz(lat, lon)`; der `try/except Exception` bleibt (fail-soft).

**`.claude/tools/staging_befehl_pruefen.py`**: `http_transport` setzt die Client-Zeitgrenze von 60 s auf 330 s (Server-Grenze `sendProxyTimeout` ist 300 s), damit das Werkzeug eine langsame, aber erfolgreiche Antwort nicht als Fehler wertet. Die Konstante wird als Modulkonstante herausgezogen, damit der Test sie am echten Öffner beobachten kann.

**Tests:** `tests/conftest.py` bekommt einen autouse-Reset der Pause. `tests/tdd/test_thunder_new_signals_enrichment.py` (Stub bei Zeile 174) wechselt vom Stub auf `fetch_snowgrid` zu `fetch_snowgrid_zusatz`, sonst entstünde ein echter Netzabruf (`_enrich_snow` verschluckt jede Ausnahme, ein falscher Stub scheitert still). Neue Datei `tests/tdd/test_3874_schnee_zusatzabruf_frist.py` im Muster von `test_provider_request_deadline.py`: lokale Testserver, keine Mocks, kein echtes Netz.

**Hinweis zur Frist:** Die 5 s sind ein Budget, keine harte Wanduhrgrenze. `httpx` zählt Verbinden und Lesen getrennt (bis rund 10 s); schnelle 503 enden nach der Kette 0+2+2+4 s bei rund 8 s, weil `stop_at_deadline` vor der Wartepause auswertet. Obergrenze in den ACs daher 12 s.

## Expected Behavior

- **Input:** Vorhersageabruf für einen Ort im Alpenraum mit aktivierter Schneeanreicherung.
- **Output:** Vorhersage mit Schneehöhe, wenn der Dienst antwortet; sonst ohne Schneehöhe, nach höchstens 12 s für den Zusatzabruf.
- **Side effects:** Pausenzustand im Prozess (60 s nach Ausfall); Journalzeile `snowgrid` / `unavailable` bei Ausfall und bei übersprungenem Abruf.

## Scope

**Enthalten:** Frist und Pause für den Schneehöhen-Zusatzabruf, Zeitgrenze des Staging-Prüfwerkzeugs.

**Nicht enthalten:** #3891 (andere Ursache), Frist und Verhalten der GeoSphere-Grundvorhersage, Telegram-Drossel.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/providers/geosphere.py` | MODIFY | Konstanten, Pausenzustand mit Lock, innerer Abruf, `fetch_snowgrid_zusatz` |
| `src/providers/openmeteo.py` | MODIFY | `_enrich_snow` nutzt `fetch_snowgrid_zusatz` |
| `.claude/tools/staging_befehl_pruefen.py` | MODIFY | Client-Zeitgrenze 60 s auf 330 s |
| `tests/conftest.py` | MODIFY | autouse-Reset der Pause |
| `tests/tdd/test_thunder_new_signals_enrichment.py` | MODIFY | Stub auf `fetch_snowgrid_zusatz` |
| `tests/tdd/test_3874_schnee_zusatzabruf_frist.py` | CREATE | neue Tests ohne Mocks |

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN ein Testserver nimmt Verbindungen an und antwortet nie WHEN `_enrich_snow` für einen Alpen-Ort läuft THEN kehrt der Aufruf in höchstens 12 s zurück und die Zeitreihe hat keine Schneehöhe
- [ ] Test 2: GIVEN der erste Abruf ist ausgefallen WHEN innerhalb der Pause ein zweiter Ort angefragt wird THEN steigt der Anfragezähler am Testserver nicht und der Aufruf dauert unter 1 s
- [ ] Test 3: GIVEN die Pause ist per Monkeypatch auf kurze Dauer gesetzt und abgelaufen WHEN erneut abgerufen wird und der Server antwortet THEN steht die Schneehöhe in der Zeitreihe und eine unmittelbar folgende Anfrage geht wieder zum Server
- [ ] Test 4: GIVEN der Server antwortet 429, 400, 503 oder gar nicht WHEN je ein Abruf läuft THEN startet nur bei 503 und Nichtantwort eine Pause
- [ ] Test 5: GIVEN eine aktive Pause WHEN ein Abruf übersprungen wird THEN steht im Journal `snowgrid` / `unavailable` mit dem eigenen `detail` und nie `self_throttled`
- [ ] Test 6: GIVEN eine aktive Pause und ein antwortender Server WHEN `fetch_combined` läuft THEN fragt es den Dienst trotzdem an; GIVEN `fetch_combined` mit verbrauchter eigener Frist WHEN es scheitert THEN ist danach keine Pause gesetzt; GIVEN die Serienfrist THEN gilt weiter 180 s
- [ ] Test 7: GIVEN ein antwortender Testserver mit gültiger SNOWGRID-Antwort WHEN `_enrich_snow` läuft THEN erscheint die Schneehöhe wie bisher
- [ ] Test 8: GIVEN `http_transport()` WHEN die wirksame Zeitgrenze am Öffner beobachtet wird (ohne real zu warten) THEN liegt sie über der Server-Grenze von 300 s

## Acceptance Criteria

- **AC-1:** Given der Schneedienst hängt und ein Ort im Alpenraum wird abgefragt / When die Vorhersage geholt wird / Then kommt sie ohne Schneehöhe zurück und der Zusatzabruf kostet höchstens 12 s (Budget 5 s; Verbinden und Lesen zählen getrennt, schnelle 503 enden nach rund 8 s).
  - Test: Echter lokaler Server nimmt an und schweigt; gemessene Dauer des Abrufs unter 12 s, Zeitreihe ohne Schneehöhe, kein Fehler nach außen.

- **AC-2:** Given der Schneedienst ist gerade ausgefallen / When innerhalb von 60 s ein zweiter Ort abgefragt wird / Then wird der Dienst gar nicht mehr angefragt und die Vorhersage kommt ohne Wartezeit.
  - Test: Anfragezähler am Testserver bleibt nach dem ersten Ausfall unverändert, zweiter Abruf dauert unter 1 s.

- **AC-3:** Given die Pause von 60 s ist abgelaufen / When ein Ort abgefragt wird und der Dienst wieder antwortet / Then steht die Schneehöhe wieder in der Vorhersage und die Pause ist gelöscht.
  - Test: Pausendauer im Test auf wenige Zehntelsekunden gesetzt; nach Ablauf kommt die Schneehöhe an, ein direkt folgender Abruf erreicht den Server erneut.

- **AC-4:** Given der Dienst antwortet mit 429 oder einem anderen 4xx-Fehler / When ein Abruf scheitert / Then entsteht keine Pause; bei 5xx, Zeitüberschreitung oder Verbindungsfehler entsteht sie.
  - Test: Testserver liefert nacheinander 429, 400 und 503 bzw. Schweigen; nur nach den beiden letzten wird der nächste Abruf ohne Netzzugriff übersprungen.

- **AC-5:** Given ein Abruf wird wegen der Pause übersprungen / When das Journal gelesen wird / Then steht dort `snowgrid` mit Ergebnis `unavailable` und einem eigenen erkennbaren Detail, nie `self_throttled`.
  - Test: Journal nach übersprungenem Abruf auslesen; Pfad, Ergebnis und Detail prüfen.

- **AC-6:** Given die GeoSphere-Grundvorhersage (`fetch_combined`) läuft / When eine Pause aktiv ist oder ihre eigene Frist verbraucht wird / Then behält sie die 180-s-Serienfrist, beachtet die Pause nicht und setzt sie auch nicht.
  - Test: Bei aktiver Pause fragt `fetch_combined` den Server weiterhin an; nach verbrauchter eigener Frist ist danach keine Pause gesetzt; die wirksame Serienfrist bleibt 180 s.

- **AC-7:** Given der Schneedienst ist gesund / When ein Ort im Alpenraum abgefragt wird / Then erscheint die Schneehöhe wie bisher in der Vorhersage.
  - Test: Testserver mit gültiger SNOWGRID-Antwort; Schneehöhe und Wasseräquivalent stehen in der Zeitreihe, Journal `snowgrid` / `ok`.

- **AC-8:** Given das Staging-Prüfwerkzeug wartet auf eine Antwort, die länger als 60 s, aber innerhalb der Server-Grenze von 300 s braucht / When es die Antwort abwartet / Then meldet es keinen Fehler.
  - Test: Die wirksame Zeitgrenze des echten Öffners aus `http_transport()` wird beobachtet (ohne real zu warten) und liegt über 300 s.

## Definition of Done

- [ ] AC-1 bis AC-8 durch Tests belegt, die vor der Umsetzung rot waren (AC-6 und AC-7 sichern Bestandsverhalten und dürfen vorher grün sein)
- [ ] Mutations-Gegenprobe durch den Adversary ohne ungefangene Verfälschung
- [ ] Alle CI-Checks grün
- [ ] Orte-Versand auf Staging mit einem Alpen-Ort zugestellt, Schneedienst-Abruf im Journal sichtbar
- [ ] Produktion ausgeliefert, Selbsttest ohne Fehler, Issue #3874 mit Ergebnis geschlossen

## Known Limitations

- Die Schneehöhe fehlt bis zu 60 s nach der Rückkehr des Dienstes.
- Die Pause gilt je Prozess, nicht prozessübergreifend.
- Gleichzeitig bereits laufende Abrufe warten jeder bis zur eigenen Frist.
- Der Fehlertext von `capped_timeout_or_raise` nennt weiter das 180-s-Budget, falls `budget_seconds` nicht mitgegeben wird.
- Verworfene Alternative: `FETCH_DEADLINE_SECONDS` global senken; das träfe die Grundvorhersage (`fix_2302_s3_geosphere_zeitbudget.md`).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Kein bestehendes ADR wird berührt; das Pausenmuster folgt `WARN_FAILURE_TTL` (60 s) und dem Prozess-Zustand mit `reset()` wie bei `ensemble_cache`.

## Changelog

- 2026-12-16: Initial spec created (Issue #3874, Refs #3869)
