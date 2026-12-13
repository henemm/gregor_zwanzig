---
spec_file: docs/specs/modules/health_status_token.md
spec_sha256: 9b297c33181a8452739a96ac8572edaf1871b3efe8028c7ec094d6306bc663fa
spec_frozen_sha256: c63f9ace31b60a5379a32a14b6ec9ad38146f7276bda7070ac6656cf951b2d8e
---

# PO-Briefing: fix-3854-health-token

- **Spec:** docs/specs/modules/health_status_token.md
- **Issue:** #3854
- **Erstellt:** 2026-12-13

## Was gebaut wird

Die öffentliche Gesundheitsabfrage verrät ohne Schlüssel nur noch „ok“ oder „degraded“; Version, Commit und Passkey-Kennung bleiben dem Schlüsselinhaber vorbehalten.

## Definition of Done

Abfrage ohne Schlüssel liefert auf Staging und Produktion exakt den Status, mit gültigem Schlüssel die volle Antwort; Deploy und Selbsttest bleiben grün.

## Wie geprüft wird

Automatische Tests prüfen Kurzform, falschen und leeren Schlüssel, Ausfall des Wetterkerns, Kontoseite und Selbsttest; Live-Abfragen nach dem Deploy bestätigen es.

## Kritische Anmerkungen

- Wer den gemeinsamen Status-Schlüssel kennt, sieht weiter alle Details; Produktion und Staging teilen denselben Schlüssel.
- Vor dem Zusammenführen muss das CI-Geheimnis angelegt sein, sonst scheitert der Staging-Warteschritt bewusst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
