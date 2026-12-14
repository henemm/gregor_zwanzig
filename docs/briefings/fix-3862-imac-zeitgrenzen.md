---
spec_file: docs/specs/modules/macos_test_zeitgrenzen.md
spec_sha256: 826626c83ff2b8563a8583908ca296ec5358084c996911fa2d29a11aeb080a76
spec_frozen_sha256: 3c7eab2224437bb81ae2359379c8146aeab98daa4bc620fa01438e21e59a3f87
---

# PO-Briefing: fix-3862-imac-zeitgrenzen

- **Spec:** docs/specs/modules/macos_test_zeitgrenzen.md
- **Issue:** #3862
- **Erstellt:** 2026-12-14

## Was gebaut wird

Der Komplett-Testlauf auf dem iMac soll unter hoher Last ohne Fehlalarme durchlaufen, ohne Linux und Prüfserver zu verändern.

## Definition of Done

Der iMac-Komplettlauf unter Last endet ohne die bisherigen 27 Roten, Linux und CI prüfen unverändert streng, der Nachweis steht im Issue.

## Wie geprüft wird

Neue Tests belegen Zeitfaktor, unveränderte Linux-Grenzen und den Verbindungsstau; ob die Chromium-Timeouts wirklich verschwinden, zeigt nur der iMac-Lauf.

## Kritische Anmerkungen

- Chromium-Timeouts werden nur gedämpft (dreifache Zeit auf macOS); die Ursache ist unbewiesen, Nachweis erst durch den iMac-Lauf.
- Statt einer robusteren Zeitschwelle wird die belegte Ursache (Verbindungsstau) behoben; die Schwelle 0,75 bleibt.
- Echte Hänger werden auf dem Mac erst nach 90 statt 30 Sekunden erkannt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
