# PO-Briefing: fix-3907-orte-mail-ein-ort

- **Spec:** docs/specs/fast/fix-3907-orte-mail-ein-ort.md
- **Issue:** #3907
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Übersicht der Orte-Mail zeigt am Handy bei einem Ort den Wert ohne Schieben, bei mehreren mindestens den ersten Ort.

## Definition of Done

Zugestellte Staging-Mail mit einem und mit drei Orten ist in 393 Punkt Breite als helles Bild belegt, Prüfwerkzeug endet erfolgreich.

## Wie geprüft wird

Tests prüfen Breite und Hinweis für 1 bis 4 Orte sowie die Sichtbarkeit im 393-Punkt-Browserbild; Lesbarkeit im echten Mailprogramm nicht.

## Kritische Anmerkungen

- Bei drei und mehr Orten bleibt Schieben nötig; nur der erste Ort ist garantiert sichtbar, wie im Ticket verlangt.
- Rund 29 Bestandstests und mehrere Referenzdateien werden mit angepasst; rein technischer Umbau ohne Inhaltsänderung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
