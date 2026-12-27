---
spec_file: docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md
spec_sha256: c68694536a791e8f525291b26b3e2a9c2fcd088b6ffd215fe7b3924f1382e51a
spec_frozen_sha256: 5883e6519dc96ff0c813bfaefccf39e2e356c049a2c1fcea70a31cab842fdd62
---

# PO-Briefing: ausnahmeliste-frontend-scheibe-b

- **Spec:** docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md
- **Issue:** #4020
- **Erstellt:** 2026-12-27

## Was gebaut wird

Vier fest eingebaute Metrik-Listen im Frontend entfallen; Reihenfolge, Hinweise und Standardwerte kommen aus dem Katalog, für Nutzer unsichtbar.

## Definition of Done

Die Ausnahmeliste sinkt von 44 auf 40, Trip-Hub, Reiter Wetter und Tages-Summe wirken unverändert, und die Prüfung auf Staging besteht.

## Wie geprüft wird

Automatische Tests prüfen Reihenfolge, Hinweise, Standardwerte und die Zahl 40; das Aussehen im Browser prüft nur die Staging-Verifikation.

## Kritische Anmerkungen

- Nur 4 von 44 Funden entfallen; Null erreicht erst nach zwei Folgescheiben, Issue bleibt offen (bewusst, dokumentiert).
- Sechs statt höchstens fünf App-Dateien, begründet mit reiner Löschung und geringem Risiko.
- Neue Trips speichern die Tages-Summe nicht mehr selbst; Python ergänzt sie beim Laden, per Test belegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
