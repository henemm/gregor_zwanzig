# Adversary Dialog — risk-engine-bewertung-4082
Spec: docs/specs/fast/risk-engine-bewertung-4082.md
Datum: 2026-12-27 17:06

## Checkliste
- [x] **AC-1:** Given Wetterwerte eines Segments an den Grenzen von Wind, Böe, Niederschlag, Regenwahrscheinlichkeit, Windchill und Sicht, When die Risiko-Bewertung läuft, Then entstehen dieselben Risiken in derselben Stufe und Reihenfolge wie heute (Sicht und Windchill unterhalb, die übrigen oberhalb der Grenze). — Beleg: test_ac1_katalog_metrik_an_der_grenze[wind_max_kmh-wind-70.0-moderate]
- [x] **AC-2:** Given ein Segment mit Gewitterstufe hoch, mittel, leicht oder keiner, When die Risiko-Bewertung läuft, Then entsteht ein Gewitter-Risiko der Stufe hoch, mittel, leicht bzw. keines, und eine hohe CAPE zählt nicht zusätzlich. — Beleg: test_thunder_low_risk_overview und test_cape_no_double_count gruen
- [x] **AC-3:** Given ein Segment, das einen exponierten Abschnitt überlappt oder nicht, When Wind und Böe unter, auf oder über den Exposition-Grenzen liegen, Then entsteht das Wind-Exposition-Risiko genau wie heute (nur bei Überlappung, hoch vor mittel), und der Unsicherheits-Hinweis kommt wie heute nur bei Vorhersage-Sicherheit 39, nicht bei 40 oder unbekannt, und nur mit einem hohen Gewitter-, Wind- oder Regen-Risiko. — Beleg: test_risiko_bewertung_4082 gruen (Exposition, Unsicherheit)
- [x] **AC-4:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für `risk_engine.py` keinen Fund `VERARBEITUNG_AUSSEN`, die Ausnahmeliste ist um 13 kleiner, und die Ratsche mit gesenktem Höchststand ist grün; die vier Methoden gibt es nicht mehr. — Beleg: test_ein_katalog_eine_verarbeitung_ratsche gruen
- [ ] **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Briefings und Alarme entstehen weiter mit denselben Risiken. — NACHGELAGERT

## Dialog

### Runde 1
Nachpruefung nach Neuaufsatz auf origin/main: 5 benannte Testdateien gruen (Beleg docs/artifacts/risk-engine-bewertung-4082/nachpruefung-tests.txt). Mutation src/output/metric_format.py risiko_stufe '>' -> '>=' roetet test_ac1_katalog_metrik_an_der_grenze[wind_max_kmh-wind-70.0-moderate] und test_leser_risiko_stufe; Datei per diff identisch zurueck. Fachlogik unveraendert, fruehere Runde VERIFIED.

### Runde 2
Beweise je AC (alle 5 Testdateien gruen):
Confirmation: AC-2 Code reference: src/output/metric_format.py:1038 - test_thunder_low_risk_overview und test_cape_no_double_count gruen
Confirmation: AC-3 Code reference: src/output/metric_format.py:1070 - test_risiko_bewertung_4082 gruen (Exposition, Unsicherheit)
Confirmation: AC-4 Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:1 - test_ein_katalog_eine_verarbeitung_ratsche gruen
Confirmation: AC-1 Code reference: src/output/metric_format.py:1062 - Mutation gefangen: test_ac1_katalog_metrik_an_der_grenze[wind_max_kmh-wind-70.0-moderate]

### Runde 3
Confirmation:
  AC: AC-1 bis AC-4
  Code reference: src/output/metric_format.py:1053
  Evidence: Tests gruen, Mutation gefangen
  Status: CONFIRMED

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
**VERIFIED**

Alle 5 Testdateien gruen, Mutation der Grenze in risiko_stufe wird gefangen; AC-5 nachgelagert.

## Verdict
**VERIFIED**

Alle 5 Testdateien gruen, Mutation gefangen; AC-5 nachgelagert.

## Geprüfte Dateien

- sha256:f650cc7fdfd8e15cb7b9a9c856d20981dbbc6556bfac88735667166d2855a0c5  src/output/metric_format.py

## Prüfbasis

- base: c5a43b0c020ac29398b44f43a0d7af9277389b5a
- blob:2376c1a3c64de3bf26a2c8b61bf5b549d81cf3e2  src/output/metric_format.py
- fp:7b9fc4167fab35caa09aafd2d55dca11514203469d1c1e8211abd95c8ef62238  src/output/metric_format.py

## Verdict
**VERIFIED**

Alle 5 Testdateien gruen, Mutation gefangen; AC-5 nachgelagert.
