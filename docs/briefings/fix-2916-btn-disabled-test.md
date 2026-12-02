---
spec_file: docs/specs/fast/fix-2916-btn-disabled-test.md
spec_sha256: 17d00d81cd082488ea3f267e9966f695896a652d6c5cb80a3082cf69e5324912
spec_frozen_sha256: 699a28495c117d7cd6abfb68a8c4588c63e0ff10a3e246d86289c634050e1da1
---

# PO-Briefing: fix-2916-btn-disabled-test

- **Spec:** docs/specs/fast/fix-2916-btn-disabled-test.md
- **Issue:** #2916
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein veralteter Oberflächentest prüft gesperrte Knöpfe künftig auf lesbare Schriftfarbe statt auf Abblendung, damit er wieder zuverlässig läuft.

## Definition of Done

Der angepasste Test und alle übrigen Fälle beider Testdateien laufen dreimal hintereinander gegen Staging grün, und beide Dateien stehen in der CI-Prüfliste.

## Wie geprüft wird

Der Test prüft gesperrt, nicht abgeblendet, richtige Schriftfarbe und Kontrast mindestens 4,5:1; die Gegenprobe, dass er bei Abblendung rot wird, läuft einmalig manuell.

## Kritische Anmerkungen

- Der Rot-Nachweis bei Abblendung (AC-2) ist nur eine einmalige manuelle Gegenprobe, kein dauerhafter automatischer Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
