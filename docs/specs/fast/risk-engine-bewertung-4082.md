---
entity_id: risk_engine_bewertung_4082
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Bewertungsregeln der Risiko-Bewertung über metric_format (#4082)

**Issue #4082** (S6d4g), Teil von #4018 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung“ auf null, ADR-0127, AC-P1 aus #3260). Muster wie #4044/#4076.
**Keine sichtbare Änderung:** dieselben Risiken (Art, Stufe, Reihenfolge) in
Mail, SMS und Telegram. Umbau, keine Umbenennung: die Bewertungsregeln wandern
aus `risk_engine.py` nach `metric_format.py`, die Engine sammelt nur noch.

## Ist

13 Funde `VERARBEITUNG_AUSSEN` in `src/services/risk_engine.py` (Höchststand
204): 4 Definitionen und 9 Aufrufe von `_check_thunder` (1 Aufruf),
`_check_catalog_metric` (6), `_check_confidence` (1), `_check_wind_exposition`
(1). Die Regeln stecken in diesen Methoden:

- Gewitter: `ThunderLevel` HIGH/MED/LOW → Risiko HIGH/MODERATE/LOW.
- Katalog-Metriken (Wind, Böe, Niederschlag, Regenwahrscheinlichkeit,
  Windchill, Sicht): Stufe aus `risk_thresholds` (`high_lt` zuerst, dann
  `high` mit `>`, dann `medium` mit `>=`); fehlende Metrik oder leere
  Schwellen → kein Risiko.
- Wind-Exposition: Wind und Böe gegen `exposition_risk_thresholds`
  (`>=`), HIGH gewinnt, sonst MODERATE.
- Unsicher: `vorhersage_unsicher(confidence_pct_min)` und mindestens ein
  HOHES Gewitter-/Wind-/Regen-Risiko → LOW_CONFIDENCE (MODERATE).

## Soll

1. **`src/output/metric_format.py`** erhält drei Leser (Rückgabe jeweils
   `Optional[RiskLevel]`, `None` = kein Risiko):
   - `gewitter_risiko_stufe(level)`: `None`/unbekannt → `None`; HIGH → HIGH,
     MED → MODERATE, LOW → LOW (Tabelle als Daten im Katalog-Modul, nicht
     als Zweige).
   - `risiko_stufe(metric_id, wert)`: Regel der Katalog-Metriken wie oben,
     identische Reihenfolge und Vergleiche (`<`, `>`, `>=`); `wert is None`,
     unbekannte Kennung, leere Schwellen → `None`.
   - `exposition_risiko_stufe(wind_kmh, boe_kmh)`: Wind und Böe je gegen
     `exposition_risk_thresholds` (`>=`); irgendeine Hochgrenze → HIGH, sonst
     irgendeine Mittelgrenze → MODERATE, sonst `None`; `None`-Werte und
     fehlende Schwellen werden übersprungen.
2. **`src/services/risk_engine.py`:** `assess_segment` sammelt die Ergebnisse
   dieser Leser plus die Zusatzfelder (`gust_kmh`, `amount_mm`, `feels_like_c`,
   `visibility_m`). Die vier Methoden `_check_thunder`,
   `_check_catalog_metric`, `_check_confidence`, `_check_wind_exposition`
   entfallen **ersatzlos** (kein Umbenennen, kein Weiterreichen an
   gleichwertige Methoden). Die Streckenüberlappung mit Exponierten Abschnitten
   (Geometrie, keine Messwert-Regel) bleibt im Engine-Modul. Regel 10
   (LOW_CONFIDENCE) steht ohne eigene Methode in `assess_segment`
   (`vorhersage_unsicher` existiert seit #4044). Reihenfolge der Regeln,
   `_deduplicate` und Ausgabe-Sortierung unverändert.
3. **Ratsche:** Eintrag `src/services/risk_engine.py` (`VERARBEITUNG_AUSSEN`:
   13) entfällt in `tests/unit/ein_katalog_ausnahmen.json`; `hoechststand`
   und `HOECHSTSTAND` in `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`
   um 13 senken (204 → 191, bzw. vom dann gültigen Stand nach Zusammenführen
   mit parallelen Teilen). Die vier Namen entfallen aus
   `VERARBEITUNGS_FUNKTIONEN` (`tests/helpers/katalog_verarbeitung_scan.py`),
   weil es sie nicht mehr gibt.

## Scope

- Geändert: `src/output/metric_format.py`, `src/services/risk_engine.py`.
- Tests: neu `tests/unit/test_risiko_bewertung_4082.py`; angepasst
  `tests/unit/test_schwellen_4044.py` (ruft `_check_confidence` direkt auf →
  über `assess_segment`), Kommentare/Docstrings in
  `tests/tdd/test_thunder_low_risk_overview.py` und
  `tests/integration/test_cape_no_double_count.py`; Ausnahmeliste, Ratsche,
  Scan-Helfer.
- Doku: Spec `docs/specs/modules/risk_engine.md` (Verweis auf die Leser).
- Nicht dabei: andere Funde aus #4018, Schwellenwerte selbst, Datenmodell
  (`Risk`, `RiskAssessment`), Frontend, Go, Nutzertexte, neue Abhängigkeiten,
  neue Berechtigungen, AppStorage-Schlüssel.

## Test Plan

- Vorher-Nachher an `assess_segment` (echter Einstieg), in TDD-RED auf
  unverändertem Stand grün: je Katalog-Metrik Werte an den Grenzen (knapp
  darunter, genau auf der Grenze, darüber, `None`), invertierte Sicht und
  Windchill, alle drei Gewitterstufen plus keine, Exposition mit Überlappung
  und ohne, Wind und Böe einzeln und gemeinsam, Unsicherheits-Hinweis bei
  39/40/None mit und ohne hohes Risiko, Reihenfolge der Risiken und
  Deduplizierung je Art.
- RED: Leser-Tests für die drei neuen Funktionen (Import schlägt fehl) und
  Ratsche mit gesenktem Höchststand.
- Gegenprobe (Mutation per String-Ersetzung mit Sicherungskopie): jeder
  Vergleich (`<`, `>`, `>=`), die Stufenzuordnung und die Reihenfolge
  `high_lt` / `high` / `medium` verfälscht → mindestens ein Test rot.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, AC-5 nach Deploy per `workflow.py nachweis`.
- Build/Tests der betroffenen Dateien grün, CI grün, Issue #4082 kommentiert
  und geschlossen, Stand in #4018.

## Acceptance Criteria

- **AC-1:** Given Wetterwerte eines Segments an den Grenzen von Wind, Böe, Niederschlag, Regenwahrscheinlichkeit, Windchill und Sicht, When die Risiko-Bewertung läuft, Then entstehen dieselben Risiken in derselben Stufe und Reihenfolge wie heute (Sicht und Windchill unterhalb, die übrigen oberhalb der Grenze).
- **AC-2:** Given ein Segment mit Gewitterstufe hoch, mittel, leicht oder keiner, When die Risiko-Bewertung läuft, Then entsteht ein Gewitter-Risiko der Stufe hoch, mittel, leicht bzw. keines, und eine hohe CAPE zählt nicht zusätzlich.
- **AC-3:** Given ein Segment, das einen exponierten Abschnitt überlappt oder nicht, When Wind und Böe unter, auf oder über den Exposition-Grenzen liegen, Then entsteht das Wind-Exposition-Risiko genau wie heute (nur bei Überlappung, hoch vor mittel), und der Unsicherheits-Hinweis kommt wie heute nur bei Vorhersage-Sicherheit 39, nicht bei 40 oder unbekannt, und nur mit einem hohen Gewitter-, Wind- oder Regen-Risiko.
- **AC-4:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für `risk_engine.py` keinen Fund `VERARBEITUNG_AUSSEN`, die Ausnahmeliste ist um 13 kleiner, und die Ratsche mit gesenktem Höchststand ist grün; die vier Methoden gibt es nicht mehr.
- **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Briefings und Alarme entstehen weiter mit denselben Risiken.
