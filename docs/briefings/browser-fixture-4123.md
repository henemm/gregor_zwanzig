---
spec_file: docs/specs/fast/browser-fixture-4123.md
spec_sha256: 5e5446b4b547c25b545dc1449c01da8af64014ff5d6e71faff4fc4b019c19e03
spec_frozen_sha256: edc413f6a34751bcfaaa7217011023936b494e9dca7e094ef917bdf1c5b21d98
---

# PO-Briefing: browser-fixture-4123

- **Spec:** docs/specs/fast/browser-fixture-4123.md
- **Issue:** #4123
- **Erstellt:** 2026-12-28

## Was gebaut wird

Tests teilen sich künftig einen Browser, Browserstarts werden gezählt, und neue Einzelstarts in Tests werden automatisch abgelehnt.

## Definition of Done

Die neuen Tests laufen grün, der Testlauf meldet die Startzahl je Browserart, und eine neue Testdatei mit eigenem Browserstart scheitert.

## Wie geprüft wird

Tests belegen gemeinsamen Browser, saubere Kontexte, Zähler samt Obergrenze und Sperrliste; die Entlastung des MacBooks wird hier nicht gemessen.

## Kritische Anmerkungen

- Dieser PR stellt keinen Bestandstest um; das MacBook-Problem bleibt bis zu den Folge-PRs bestehen.
- Nachmessung am MacBook liegt bei der Infrastruktur und ist nicht Teil der Abnahme.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
