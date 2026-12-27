# Adversary Dialog — risk-engine-bewertung-4082
Spec: docs/specs/fast/risk-engine-bewertung-4082.md
Datum: 2026-12-27 07:00

## Checkliste
- [x] **AC-1:** Given Wetterwerte eines Segments an den Grenzen von Wind, Böe, Niederschlag, Regenwahrscheinlichkeit, Windchill und Sicht, When die Risiko-Bewertung läuft, Then entstehen dieselben Risiken in derselben Stufe und Reihenfolge wie heute (Sicht und Windchill unterhalb, die übrigen oberhalb der Grenze). — Beleg: Beleg-AC1 risiko_stufe gleich alt, 0 von 20000 Differenzfaellen
- [x] **AC-2:** Given ein Segment mit Gewitterstufe hoch, mittel, leicht oder keiner, When die Risiko-Bewertung läuft, Then entsteht ein Gewitter-Risiko der Stufe hoch, mittel, leicht bzw. keines, und eine hohe CAPE zählt nicht zusätzlich. — Beleg: Beleg-AC2 Gewitterstufe ueber Tabelle, vier Mutationen gefangen
- [x] **AC-3:** Given ein Segment, das einen exponierten Abschnitt überlappt oder nicht, When Wind und Böe unter, auf oder über den Exposition-Grenzen liegen, Then entsteht das Wind-Exposition-Risiko genau wie heute (nur bei Überlappung, hoch vor mittel), und der Unsicherheits-Hinweis kommt wie heute nur bei Vorhersage-Sicherheit 39, nicht bei 40 oder unbekannt, und nur mit einem hohen Gewitter-, Wind- oder Regen-Risiko. — Beleg: Beleg-AC3 Exposition und Regel 10 wie alt, Mutationen gefangen
- [x] **AC-4:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für `risk_engine.py` keinen Fund `VERARBEITUNG_AUSSEN`, die Ausnahmeliste ist um 13 kleiner, und die Ratsche mit gesenktem Höchststand ist grün; die vier Methoden gibt es nicht mehr. — Beleg: Beleg-AC4 vier Methoden entfernt, Ratsche gruen
- [ ] **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Briefings und Alarme entstehen weiter mit denselben Risiken. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Runde 1. Code reference: src/output/metric_format.py:835 (risiko_stufe: high_lt `<`, high `>`, medium `>=`, Reihenfolge wie alt), src/output/metric_format.py:852 (exposition_risiko_stufe: HIGH vor MODERATE, `>=`), src/services/risk_engine.py:59-107 (assess_segment sammelt nur; vier _check_*-Methoden entfernt). Benannte Tests (test_risiko_bewertung_4082, test_schwellen_4044, test_thunder_low_risk_overview, test_cape_no_double_count, Ratsche): 335 passed. Differentialtest alt (cb364b18c) gegen neu: 20000 Zufallsfaelle an Grenzwerten (Wind/Boe/Niederschlag/POP/Windchill/Sicht/Gewitter/Sicherheit 39/40/None/Exposition mit/ohne Ueberlappung): 0 Abweichungen.
**Implementierer:** Nicht erreichbar (Isolation); Verhalten gleich laut Spec.

### Runde 2
**Adversary:** Runde 2, Mutations-Gegenprobe (33 String-Ersetzungen mit externer Sicherung im Scratchpad). Code reference: src/output/metric_format.py:820-868, src/services/risk_engine.py:72-107. Jeder Vergleich (`<`,`<=`,`>`,`>=`), Reihenfolge high_lt/high/medium, Gewitter-Stufenzuordnung (4 Varianten), Exposition HIGH vor MODERATE, Wind- bzw. Boe-Pfad entfernt, Ueberlappungsgeometrie, Regel 10 (Sicherheitspruefung, HIGH-Pruefung, Typmenge, Stufe), Zusatzfelder, Typzuordnung je Metrik: alle gefangen (32 KILLED). Einzig ueberlebt: Vertauschen der Reihenfolge Wind/Boe-Regel (beide RiskType.WIND, _deduplicate behaelt hoechste Stufe) -> aequivalenter Mutant. Originale per diff identisch wiederhergestellt. Die Tests laufen ueber assess_segment (echter Einstieg), dort wo die Zusicherung wirkt; die vier Methoden sind laut Diff entfernt.
**Implementierer:** Nicht erreichbar.

### Runde 3
**Adversary:** Runde 3, Bestaetigungen je Punkt.
Confirmation: AC-1 Beleg-AC1 risiko_stufe gleich alt, 0 von 20000 Differenzfaellen
Code reference: src/output/metric_format.py:835
Confirmation: AC-2 Beleg-AC2 Gewitterstufe ueber Tabelle, vier Mutationen gefangen
Code reference: src/output/metric_format.py:820
Confirmation: AC-3 Beleg-AC3 Exposition und Regel 10 wie alt, Mutationen gefangen
Code reference: src/services/risk_engine.py:92
Confirmation: AC-4 Beleg-AC4 vier Methoden entfernt, Ratsche gruen
Code reference: src/services/risk_engine.py:124
**Implementierer:** Nicht erreichbar.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Segmentwerte, Katalogschwellen aus app.metric_catalog (echter Katalog); Referenzverhalten aus Commit cb364b18c (git show). Keine Mocks im Differentialtest.

## Verdict
**VERIFIED**

Alle AC-1 bis AC-4 belegt; 335 Tests gruen; 32/33 Mutationen gefangen (1 aequivalent); 20000 Differentialfaelle alt/neu ohne Abweichung. Code reference: src/services/risk_engine.py:59, src/output/metric_format.py:835.

## Verdict
**VERIFIED**

Alle AC-1 bis AC-4 belegt; 335 Tests gruen; 32/33 Mutationen gefangen (1 aequivalent); 20000 Differentialfaelle ohne Abweichung.

## Geprüfte Dateien

- sha256:d9590ce389621f8fa719fdbbf7acc555504c79b22f551df317f95bc7184701be  src/output/metric_format.py
- sha256:a677f6c2439427acc44ef320deab46ab4ac9d104cfb5ffe77ea34cfa3e802a2c  src/services/risk_engine.py

## Prüfbasis

- base: cb364b18c414c52f18716972cecae92bd8261c90
- blob:19838d8d77178db0ea4577bf85c431d97ac0dfc2  src/output/metric_format.py
- blob:4695d5e86d399a83b54d55a9a4d42a1a8a31ad36  src/services/risk_engine.py
- fp:7b9fc4167fab35caa09aafd2d55dca11514203469d1c1e8211abd95c8ef62238  src/output/metric_format.py
- fp:f55ea71b6444e8527f56825a97f13e8ec0887f781b99a15faddcf6dfd1b15aaa  src/services/risk_engine.py
