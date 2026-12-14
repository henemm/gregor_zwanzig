---
spec_file: docs/specs/modules/macos_test_zeitgrenzen.md
spec_sha256: 3b9c4203036e42efe7951150fc865d34e7ecea606ad23c5c7dddcdb422b65092
spec_frozen_sha256: 52db9cebdc601ab4ddc6e230b398af5716072cc9bc624bc7716d4e38c2a74d3a
---

# PO-Briefing: fix-3862-imac-zeitgrenzen

- **Spec:** docs/specs/modules/macos_test_zeitgrenzen.md
- **Issue:** #3862
- **Erstellt:** 2026-12-14

## Was gebaut wird

Der Komplett-Testlauf auf dem iMac soll unter hoher Last ohne Fehlalarme durchlaufen, ohne Linux und Prüfserver zu verändern.

## Definition of Done

Linux und CI prüfen unverändert streng; der iMac-Komplettlauf ohne die bisherigen 27 Roten wird nach dem Zusammenführen im Issue belegt.

## Wie geprüft wird

Neue Tests belegen Zeitfaktor, unveränderte Linux-Grenzen und den Verbindungsstau; ob die Chromium-Timeouts wirklich verschwinden, zeigt nur der iMac-Lauf.

## Kritische Anmerkungen

- Der iMac-Beleg ist nachgelagert, erst nach dem Zusammenführen möglich; Chromium-Timeouts sind bis dahin nur gedämpft, Ursache unbewiesen.
- Echte Hänger werden auf dem Mac erst nach 90 statt 30 Sekunden erkannt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
