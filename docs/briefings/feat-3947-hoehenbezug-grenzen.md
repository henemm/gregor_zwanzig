---
spec_file: docs/specs/fast/feat-3947-hoehenbezug-grenzen.md
spec_sha256: f80688fcc04c4fd78533c39d9d6f479a99f5c77161936c16f81f5f53cf12a170
spec_frozen_sha256: 6d9dd4c34ad2496d9d49bbb723fa0873d9741aec35971ccacf429d0269613300
---

# PO-Briefing: feat-3947-hoehenbezug-grenzen

- **Spec:** docs/specs/fast/feat-3947-hoehenbezug-grenzen.md
- **Issue:** #3947
- **Erstellt:** 2026-12-24

## Was gebaut wird

Der Reiter Wetter nennt bei Nullgrad- und Schneefallgrenze richtig, worauf sich die Höhengrenzen beziehen.

## Sichtbare Änderung

- **Heute:** Beide zeigen „m über höchster Stelle“, auch bei Orten.
- **Danach:** Grenzen tragen „m rel.“, Orte nennen „Ortshöhe“.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Live zeigen Trips und Orte an beiden Grenzen den passenden Höhenbezug, auf Deutsch und Englisch.

## Wie geprüft wird

Tests und Durchklicken auf der Testumgebung prüfen Texte und Fehlermeldung, nicht erneut Färbung oder Alarme.

## Kritische Anmerkungen

- Ticket nicht lesbar; geprüft gegen Kernanliegen und frühere Gesamt-Vorgabe.
- Orte ohne Höhe bekommen im Reiter keinen Hinweis, obwohl der Lieferplan einen nannte.
- Neue Server-Angabe und Fehlermeldung fehlen im automatischen Testplan.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
