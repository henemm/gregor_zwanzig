---
spec_file: docs/specs/modules/volllauf_sperre_3884.md
spec_sha256: db4325c520bb740e889be7d5c2f898f37a841a9694c84a314454f702f2352089
spec_frozen_sha256: 548accc93255539b85f01796a24f3a2d09cabdca71cdc55ea58b3fc1ef0110bf
---

# PO-Briefing: volllauf-sperre-3884

- **Spec:** docs/specs/modules/volllauf_sperre_3884.md
- **Issue:** #3884
- **Erstellt:** 2026-12-16

## Was gebaut wird

Zwei gleichzeitig gestartete Volltestläufe auf dem Server laufen nacheinander, und der zweite meldet, dass er wartet.

## Definition of Done

Gleichzeitig gestartete Läufe von Gregor und agent-os-openspec laufen nacheinander, der zweite nennt den Halter, und ein kompletter Volllauf endet grün.

## Wie geprüft wird

Echte Testprozesse belegen Warten, Ausnahmen und Fehlerfälle; das gleichzeitige Starten auf dem Server belegt nur ein Protokoll, keinen automatischen Test.

## Kritische Anmerkungen

- Aus Arbeitskopien zählt die Wartezeit bis zu agent-os-openspec#885 noch gegen die 3000-Sekunden-Grenze.
- Nur Läufe über den ganzen Testbestand warten; kleinere Läufe nie (Eingrenzung wegen Mail-Prüfung, beschlossene Lösung bleibt).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
