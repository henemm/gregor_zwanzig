---
spec_file: docs/specs/fast/feat-3947-hoehenbezug-grenzen.md
spec_sha256: cc7c14d4b149c71a0006309fe8eab90bf4732af768ff33e30ab7f8b59b213dd8
spec_frozen_sha256: 2a75b3c9d910052fe04d05ea4be52857db72379e37863d27b2f1fbc479cda030
---

# PO-Briefing: feat-3947-hoehenbezug-grenzen

- **Spec:** docs/specs/fast/feat-3947-hoehenbezug-grenzen.md
- **Issue:** #3947
- **Erstellt:** 2026-12-24

## Was gebaut wird

Der Reiter Wetter sagt bei Nullgrad- und Schneefallgrenze richtig, worauf sich die Höhengrenzen beziehen.

## Sichtbare Änderung

- **Heute:** Unter beiden Namen steht „m · m über höchster Stelle“, auch bei Orten. Grün-Angabe und Alarm-Satz nennen nur „m“.
- **Danach:** Trips zeigen „m rel. · m über höchster Stelle“, Orte „m rel. · m über Ortshöhe“, auch auf Englisch. Beispiel: „grün: ab 300 m rel.“
- **Was wegfällt oder schlechter wird:** Nur die bei Orten falsche Angabe „über höchster Stelle“. Sonst nichts.

## Definition of Done

Live zeigen Trips und Orte an beiden Grenzen den passenden Höhenbezug mit „m rel.“, auf Deutsch und Englisch.

## Wie geprüft wird

Automatische Tests und Durchklicken auf der Testumgebung prüfen Texte und Fehlermeldung; Färbung und Alarme werden nicht neu geprüft.

## Kritische Anmerkungen

- Orte ohne Höhe bekommen im Reiter keinen Hinweis; der Lieferplan nannte einen, das Ticket nicht.
- Der Testplan nennt Fehlermeldung und negative Grenzen nicht; die Fehlermeldung wird von Hand geprüft.
- Ob die Eingabefelder selbst „m rel.“ zeigen, verlangt kein Kriterium ausdrücklich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
