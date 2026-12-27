---
entity_id: schwelle_risk_befehl_kurzfassung_4044
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Grenzen in Risiko-Bewertung, Befehls-Antwort und Kurzfassung in den Katalog (#4044)

**Issue #4044** (S6d3f), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung“ auf null, ADR-0127). Muster wie #4039/#4040. Keine sichtbare
Änderung: Risiken, Telegram-Knöpfe und Kurzfassungs-Sätze bleiben gleich.

## Ist

4 Funde SCHWELLE (Höchststand 238):

- `src/services/risk_engine.py` (1): `_check_confidence` prüft
  `confidence_pct_min >= 40`.
- `src/services/trip_command_processor.py` (2): `_timeline_buttons` prüft
  `wind_max >= 40` sowie `pop >= 30 or precip >= 1.0`.
- `src/output/renderers/compact_summary.py` (1): Regen den ganzen Tag, Spitze
  `avg_rain > 0 and peak_val >= avg_rain * 2`.

## Soll

1. **Katalog** `src/app/metric_catalog.py`:
   - `VORHERSAGE_UNSICHER_UNTER_PCT = 40` (Verlässlichkeits-Hinweis; macht
     `confidence` nicht wählbar, #710).
   - `AUFKLAPPEN_AB = {"wind": 40, "rain_probability": 30, "precipitation": 1.0}`
     (ab diesem Wert, einschließlich, erscheint der Detail-Knopf).
   - `REGEN_SPITZE_AB_SCHNITT_FAKTOR = 2`.
2. **Verarbeitung** `src/output/metric_format.py`:
   - `vorhersage_unsicher(pct) -> bool`: `None` → False, sonst `pct < 40`.
   - `aufklappen_lohnt(metric_id, wert) -> bool`: `None` → False, sonst
     `wert >= AUFKLAPPEN_AB[metric_id]`.
   - `regen_spitze_sticht_heraus(spitze, schnitt) -> bool`:
     `schnitt > 0 and spitze >= schnitt * FAKTOR`.
3. **Aufrufer** fragen nur noch den Leser; `peak_hour is not None` bleibt an
   der Stelle.
4. **Ratsche:** Einträge SCHWELLE der drei Dateien entfallen in
   `tests/unit/ein_katalog_ausnahmen.json` (andere Arten dieser Dateien
   bleiben), `hoechststand`/`HOECHSTSTAND` um 4 senken (238 → 234; nach
   Zusammenführen mit #4043 entsprechend vom dann gültigen Stand). Neue
   Katalog-Liste mit Kennungen wird im Listen-Register
   (`tests/helpers/metrik_listen_scan.py`) eingetragen.

## Scope

- Geändert: `metric_catalog.py`, `metric_format.py`, `risk_engine.py`,
  `trip_command_processor.py`, `compact_summary.py`.
- Tests: neu `tests/unit/test_schwellen_4044.py`; Ausnahmeliste, Ratsche,
  Listen-Register.
- Nicht dabei: übrige SCHWELLE-Dateien (#4043, #4045, #4046), andere Arten
  (VERARBEITUNG_AUSSEN usw.), Frontend, Go, Nutzertexte, Datenmodell.

## Test Plan

- Vorher-Nachher an den echten Aufrufern, in TDD-RED auf unverändertem Stand
  grün: Risiko-Liste an den Grenzen (39/40/None mit und ohne hohes Risiko),
  Knopf-Liste (Wind 39/40/None, Regenwahrscheinlichkeit 29/30/None, Regen
  0,9/1,0/None), Regenmuster (Spitze knapp unter / genau doppelter Schnitt,
  Schnitt 0).
- RED: Leser-Tests und Ratsche mit gesenktem Höchststand.
- Gegenprobe: jede Grenze bzw. jeder Vergleich verfälscht → Test rot.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, AC-5 nach Deploy per `workflow.py nachweis`.
- CI grün, Issue #4044 kommentiert und geschlossen, Stand in #4017.

## Acceptance Criteria

- **AC-1:** Given eine Segment-Zusammenfassung mit hohem Wind-, Regen- oder Gewitterrisiko, When die Vorhersage-Sicherheit 39, 40 oder unbekannt ist, Then erscheint der Unsicherheits-Hinweis wie heute nur bei 39, und ohne hohes Risiko nie.
- **AC-2:** Given ein Tag in der Telegram-Zeitleiste, When Wind 39/40, Regenwahrscheinlichkeit 29/30 oder Regenmenge 0,9/1,0 oder unbekannt sind, Then erscheinen die Detail-Knöpfe für Wind und Niederschlag genau wie heute (ab 40, ab 30, ab 1,0 einschließlich).
- **AC-3:** Given Regen in allen Stunden eines Tages, When die stärkste Stunde genau das Doppelte des Durchschnitts erreicht oder knapp darunter bleibt, Then nennt die Kurzfassung wie heute die Spitzenstunde bzw. „durchgehend“.
- **AC-4:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für die drei Dateien keinen SCHWELLE-Fund, die Ausnahmeliste ist um 4 kleiner und die Ratsche mit gesenktem Höchststand grün.
- **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Briefings sowie Befehls-Antworten entstehen weiter ohne Fehler.
