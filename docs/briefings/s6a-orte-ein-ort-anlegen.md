# PO-Briefing: s6a-orte-ein-ort-anlegen

- **Spec:** docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md
- **Issue:** #3587
- **Erstellt:** 2026-11-30

## Was gebaut wird

Orte-Abos lassen sich mit nur einem Ort anlegen, und die Anzeige sagt „1 Ort“ statt „1 Orte“.

## Definition of Done

Mit einem gewählten Ort sind Weiter, Wetter, Zustellung und Aktivieren frei; Status-Zeile und Startseite zeigen „1 Ort“.

## Wie geprüft wird

Automatische Oberflächentests für alle sechs Kriterien, deutsch und englisch; echtes Speichern auf Staging prüft kein automatischer Test.

## Kritische Anmerkungen

- Der Test zu Kriterium 4 prüft nur die Freigabe der Knöpfe, nicht das tatsächliche Anlegen mit einem Ort.
- Die Handy-Ansicht aus Kriterium 1 ist im Testplan nicht ausdrücklich genannt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
