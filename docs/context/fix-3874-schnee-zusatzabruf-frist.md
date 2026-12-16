# Context: fix-3874-schnee-zusatzabruf-frist

Issue #3874 · Refs #3869 · Stand 2026-12-16 · #3891 gehört ausdrücklich nicht dazu

## Request Summary
Versände mit Orten im Alpenraum warteten auf Staging bis zu 180 s auf den Schneehöhen-Zusatzwert
(GeoSphere SNOWGRID), weil der Dienst nicht antwortete. Der Zusatzabruf braucht eine kurze eigene
Frist und nach einem Ausfall eine kurze Pause. Log-Beleg: Issue-Kommentar vom 16.12.2026.

## Related Files
| Datei | Relevanz |
|---|---|
| `src/providers/openmeteo.py` `_enrich_snow` | ruft `fetch_snowgrid(lat, lon)` ohne Frist, für jeden Ort/jedes Segment |
| `src/providers/geosphere.py` `fetch_snowgrid`, `_request`, `fetch_combined` | `deadline_at` vorhanden; Vorgabe `FETCH_DEADLINE_SECONDS = 180`; fängt Fehler selbst und journalisiert |
| `src/providers/http.py` | geteilte Fristbausteine (unverändert lassen) |
| `.claude/tools/staging_befehl_pruefen.py` `http_transport` | Client-Zeitgrenze 60 s, Server 300 s (`sendProxyTimeout`); genutzt auch von Kanal-, Mail- und Messlauf-Werkzeug |
| `tests/conftest.py` | autouse-Resets für Prozess-Zustände; neue Pause braucht einen |
| `tests/tdd/test_provider_request_deadline.py` | `_HangingServer`, `_geo_ruesten`: Testmuster ohne Mocks |
| `tests/tdd/test_thunder_new_signals_enrichment.py:174` | Stub `fetch_snowgrid(self, lat, lon)` ohne `deadline_at`; muss das Argument annehmen |

## Existing Patterns
- `warn_egress.WARN_FAILURE_TTL = 60.0`: kurzes Fenster nach Ausfall.
- `ensemble_cache`: Pause als Prozess-Zustand mit `reset()` und conftest-Fixture.

## Existing Specs
- `docs/specs/modules/fix_2302_s3_geosphere_zeitbudget.md` (180 s, gemeinsame Serienfrist in `fetch_combined`)

## Risks & Considerations
- `fetch_combined` behält Frist und Verhalten; die Pause wird nur im Zusatzabruf beachtet.
- 429/4xx lösen keine Pause aus (kein Dienstausfall).
- Prozess-Zustand mit Parallelabrufen: Lock nötig.
- Schnelle 503: `stop_at_deadline` wertet vor der Wartepause aus; die Kette endet nach 0+2+2+4 s, also bei rund 8 s statt 5 s.

## Vorarbeit für die Analyse (Ursache ist geklärt, nicht neu herleiten)
- Gemessen 16.12.2026, fünf Abrufe gegen den echten Schneedienst: 0,20–0,31 s, alle HTTP 200. 5 s Frist lässt reichlich Reserve.
- Schnittvorschlag: `fetch_snowgrid` merkt im vorhandenen Fehlerzweig einen Dienstausfall (Zeitüberschreitung, Verbindungsfehler, 5xx, Zeitbudget; nicht 429/4xx) und löscht ihn bei Erfolg; nur der Zusatzabruf aus `_enrich_snow` liest die Pause und setzt die 5-s-Frist.
- Übersprungene Abrufe als `unavailable` journalisieren: die Überwachung (`check-gregor20.sh` 2e-e) alarmiert nach Ausfalldauer über 48 h, nicht nach Anzahl; `self_throttled` würde dort fälschlich „Gregor bremst sich selbst“ melden.
- `_enrich_snow` verschluckt jede Ausnahme: ein Stub ohne `deadline_at` scheitert still statt rot.

## Auftragsrahmen (Leitung)
- Keinen Volllauf starten, solange ein anderer läuft (#3884).
- Nach Abschluss Ergebnis an die Leitung wAQ (gzleitung) melden, dann den eigenen Bereich schließen.

## Analysis

**Typ:** Bugfix. Ursache im Issue mit Log belegt; deshalb ohne erneute Bug-Intake- und Planungsagenten, Code gegengelesen.

### Befund am Code
- `_enrich_snow` (`openmeteo.py:545`) ruft ohne `deadline_at` auf, also gilt die 180-s-Vorgabe aus `geosphere.py:67`.
- Korrektur am Schnittvorschlag: den Ausfall NICHT allgemein in `fetch_snowgrid` merken. In `fetch_combined` kann eine langsame Grundvorhersage die Serienfrist verbrauchen; dann wirft schon der Kopf-Check (`ProviderRequestError`), ohne dass der Schneedienst gefragt wurde, und die Pause wäre falsch. Gelesen UND gesetzt wird sie daher nur auf dem Zusatzweg.
- Die 5 s sind ein Budget, keine harte Wanduhrgrenze: `httpx` zählt Verbinden und Lesen getrennt (bis rund 10 s), schnelle 503 enden nach rund 8 s. AC-Obergrenze daher 12 s statt 5 s formulieren.

### Varianten
| Variante | Wartezeit bei Ausfall, 6 Orte nacheinander | Nebenwirkung |
|---|---|---|
| heute | bis 6 × 180 s | keine |
| nur Frist 5 s | rund 30 s | keine |
| **Frist 5 s + 60 s Pause (Empfehlung)** | rund 5–10 s | Schneehöhe fehlt bis 60 s nach Rückkehr des Dienstes |
| `FETCH_DEADLINE_SECONDS` global senken (verworfen) | je nach Wert | trifft die Grundvorhersage (fix_2302_s3) |

Kein ADR kippt; Pausenmuster wie `WARN_FAILURE_TTL`.

### Technischer Ansatz
1. `geosphere.py`: Konstanten (5 s, 60 s), Pausenzustand mit Lock und monotoner Uhr, Reset-Funktion; eigener Zusatzabruf, der Pause prüft, Frist setzt, Ausfall klassifiziert (Timeout, Verbindungsfehler, 5xx, Zeitbudget; nicht 429/4xx) und bei Erfolg löscht. `fetch_snowgrid` und `fetch_combined` behalten ihr Verhalten.
2. `openmeteo.py`: `_enrich_snow` nutzt den Zusatzabruf.
3. Übersprungener Abruf: Journal `unavailable` mit eigenem `detail`.
4. `staging_befehl_pruefen.py`: Client-Zeitgrenze über 300 s.

### Betroffene Dateien
| Datei | Änderung |
|---|---|
| `src/providers/geosphere.py` | MODIFY |
| `src/providers/openmeteo.py` | MODIFY |
| `.claude/tools/staging_befehl_pruefen.py` | MODIFY |
| `tests/conftest.py` | MODIFY (Reset-Fixture) |
| `tests/tdd/test_thunder_new_signals_enrichment.py` | MODIFY (Stub-Signatur) |
| `tests/tdd/test_3874_schnee_zusatzabruf_frist.py` | CREATE |

Umfang: rund 70 Zeilen App-Code. **Risiko: niedrig** (Zusatzwert, fail-soft).

### Offene Fragen
Keine.
