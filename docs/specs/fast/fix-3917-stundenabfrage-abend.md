---
entity_id: fix_3917_stundenabfrage_abend
type: fast
created: 2026-12-25
status: draft
issue: 3917
supersedes: []
---

# Mini-Spec: Stundenabfrage per Befehl zeigt Abendstunden bei Modellende vor Mitternacht

**Issue #3917** (Nebenbefund aus #3904, Teil von #2733, ADR-0141).

## Problem

Die Stundenabfrage per Befehl („Stunden morgen“ per Telegram, E-Mail, SMS)
liest aus dem Wetter-Snapshot, den `_fetch_and_save_snapshot`
(`src/services/trip_command_processor.py`) mit
`scheduler._fetch_weather(all_segments)` lädt, also **ohne** `ergaenzen_bis`.
Die Modellende-Ergänzung (#3904) reicht damit nur bis Segmentende (Ankunft).
Endet das Wettermodell zwischen Ankunft und Ortsmitternacht, fehlen die
Abendstunden; die Gewitterspalte zeigt für fehlende Werte das Fehlzeichen „—“,
das in dieser Spalte zugleich „kein Gewitter“ bedeutet: eine stille Entwarnung.

## Änderung

1. `_fetch_and_save_snapshot` übergibt `ergaenzen_bis=_ortsmitternacht(all_segments)`
   (dieselbe Helferfunktion wie der Trip-Ausblick, #3904), nur wenn der
   `_fetch_weather` des Zeitplaners den Parameter kennt (`nimmt_ergaenzen_bis`).
2. In `_handle_hours_drilldown` ist das Fehlzeichen der Gewitterspalte „?“ statt
   „—“. Ein gemessenes „kein Gewitter“ (Stufe NONE) bleibt „—“.

Betroffene Datei: `src/services/trip_command_processor.py` (≈ 5 Zeilen).

## Acceptance Criteria

- **AC-1:** Given Wettermodell endet 20 Uhr Ortszeit, Ankunft 16 Uhr, das Ergänzungsmodell meldet für 22 Uhr ein Gewitter / When der Nutzer die Stundenabfrage „morgen“ per Befehl auslöst und der Snapshot neu geladen wird / Then die Zeile 22 Uhr zeigt das Gewitter und nicht „—“.
- **AC-2:** Given im Snapshot fehlt für eine Stunde der Gewitterwert, Temperatur ist vorhanden / When die Stundenabfrage diese Stunde ausgibt / Then die Gewitterspalte zeigt „?“, nicht „—“ (keine stille Entwarnung).
- **AC-3:** Given für eine Stunde ist ausdrücklich „kein Gewitter“ (Stufe NONE) gemessen / When die Stundenabfrage diese Stunde ausgibt / Then die Gewitterspalte zeigt weiterhin „—“.

## Scope

Nur der On-Demand-Snapshot der Befehlsabfrage und die Gewitterspalte der
Stundenabfrage. Nicht dabei: Briefing-Mails und Trip-Ausblick (bereits #3904),
das 12-Stunden-Fenster „heute“.

## Test Plan

- Kern-Test (ohne Netz, ohne Mock-Theater): Snapshot aus einer echten
  `NormalizedTimeseries` mit fehlendem Gewitterwert und mit Stufe NONE schreiben,
  `TripCommandProcessor._handle_hours_drilldown` aufrufen, Zeilen prüfen (AC-2, AC-3).
- Kern-Test: `_fetch_and_save_snapshot` mit einem Zeitplaner-Ersatz, dessen
  `_fetch_weather` `ergaenzen_bis` annimmt und eine Reihe bis zur übergebenen
  Grenze liefert; die 22-Uhr-Zeile der Stundenabfrage zeigt das Gewitter (AC-1).
- Nach Deploy: Stundenabfrage per Befehl auf Staging (`/e2e-verify`).

## Definition of Done

Alle drei ACs durch rote, dann grüne Tests belegt; betroffene Testdateien grün;
Staging-Abfrage geprüft; live ausgeliefert; Issue geschlossen.
