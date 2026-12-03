---
entity_id: fix-3708-deviation-pruefaufruf
type: bugfix
created: 2026-12-02
status: draft
workflow: fix-3708-deviation-pruefaufruf
issue: 3708
---

# Mini-Spec: Abweichungs-Gate — eindeutiger Prüfaufruf je Testmail (#3708)

## Problem

`scripts/send_gate_test_mails.py --only deviation` sendet vier Abweichungs-Alarm-Mails
(Trip, Vergleich, Trip-Schwelle, Vergleich-Schwelle) mit demselben Lauf-Token und druckt je
Fall einen Prüfaufruf mit `--subject-contains <token>`. Der Prüfer
(`deviation_alert_mail_validator.py`) nimmt die neueste passende Mail — bei allen vier Aufrufen
dieselbe (Vergleich-Schwelle). Die Trip-Aufrufe enden deshalb mit Exit 1, obwohl die Mails richtig sind.

## Was ändert sich

- `deviation_pruefaufruf(fall, token, lang)` druckt je Fall einen eindeutigen Betreff-Filter:
  - `trip` → `[GATE3626 <token>]`
  - `vergleich` → `GATE3626 <token> Ort`
  - `trip-schwelle` → `[GATE3692 <token>]`
  - `vergleich-schwelle` → `GATE3692 <token> Ort`
  (Fall-Präfix aus dem Fixture-Namen bzw. Ortsnamen der Sendefunktion; beim Trip schließende Klammer,
  damit der Filter nicht auf die Vergleichs-Mail desselben Präfixes passt.)
- Der Filter wird aus einer gemeinsamen Quelle abgeleitet (Präfix-Konstanten), die auch die
  Sendefunktionen für Trip-Namen bzw. Ortsnamen nutzen — kein zweiter, driftender Wortlaut.
- Bestehender Test `test_ac7_…` in `tests/tdd/test_3626_deviation_gate_testmails.py`, der
  `--subject-contains == token` verlangt, wird auf die neue Zusicherung umgestellt.
- `/e2e-verify` (`.claude/commands/e2e-verify.md`, Abschnitt Abweichungs-Alarm): Beispielaufrufe
  mit den fallgenauen Filtern statt `<token>`, Hinweis, dass der gedruckte Aufruf zu verwenden ist.

## Was darf sich nicht ändern

- Inhalt, Betreff, Empfänger und Reihenfolge der vier Testmails.
- Prüfer (`deviation_alert_mail_validator.py`) bleibt unverändert.
- `--konfig`, `--kontext`, `--lang` im gedruckten Aufruf bleiben wie bisher.

## Acceptance Criteria

**AC-1:** Given ein Lauf `send_gate_test_mails.py --only deviation` (DE und EN) mit den vier echt
gerenderten, am Draht abgefangenen Mails, When man den `--subject-contains`-Wert jedes gedruckten
Prüfaufrufs gegen die dekodierten Betreffe aller vier Mails hält, Then passt jeder Wert auf genau
eine Mail, und zwar auf die Mail seines eigenen Falls (gleiche Position in der Versandreihenfolge).

**AC-2:** Given derselbe Lauf, When man die gedruckten Prüfaufrufe zerlegt, Then enthält jeder
`--subject-contains`-Wert das Lauf-Token, und `--kontext`, `--konfig`, `--lang` sind unverändert
(Kontext `trip`/`vergleich`, Fixture des Falls, Sprache des Laufs).

**AC-3:** Given die Abnahme-Anleitung `/e2e-verify`, Abschnitt Abweichungs-Alarm, When ein Prüfer
die dortigen Beispielaufrufe liest, Then stehen dort für alle vier Fälle fallgenaue
`--subject-contains`-Werte statt des bloßen Tokens.

## Manuelle Test-Schritte

1. Auf Staging `uv run python3 scripts/send_gate_test_mails.py --only deviation` ausführen.
2. Die vier gedruckten Prüfaufrufe ausführen: alle Exit 0.

## Inline-Test

- [ ] Kern-Test (AC-1/AC-2): jeder gedruckte Aufruf trifft genau seine Mail (DE + EN), über das
      vorhandene Draht-Fixture, ohne Mock.
