---
spec_file: docs/specs/modules/feat_3663_staging_config_zusammen.md
spec_sha256: e4d05923740e42bec09958ac04556725d73168b36d9ee1d3445e33bd9070e5d9
spec_frozen_sha256: f9e9612a3a25e237ae697950e623d1a6bc9a8edec4bd85e803898794f273f675
---

# PO-Briefing: feat-3663-staging-config-zusammen

- **Spec:** docs/specs/modules/feat_3663_staging_config_zusammen.md
- **Issue:** #3663
- **Erstellt:** 2026-12-01

## Was gebaut wird

Drei getrennte Staging-Testkonfigurationen werden zu einer gemeinsamen zusammengeführt; für Nutzer des Produkts ändert sich nichts.

## Definition of Done

Eine gemeinsame Konfiguration listet alle drei Prüfläufe, die alten Dateien sind weg, und auf Staging stimmen die Ergebnisse je Testfall mit vorher überein.

## Wie geprüft wird

Automatische Tests prüfen Aufbau, gelöschte Dateien und Verweise; Staging-Läufe folgen erst nach dem Merge, sechs vorbestehende rote Testfälle bleiben rot.

## Kritische Anmerkungen

- Scheibe B (774, bundle-i, fix-1047) und Bestandsaufnahme fehlen, verschoben in Folge-Ticket 3688; Ticket nur teilweise erfüllt.
- Die 1350-Reparatur entfällt, weil deren Konfiguration bereits gelöscht ist.
- Der 1393-Lauf war bisher nie ausführbar; sein Staging-Ergebnis hat keine Vergleichsbasis.

## Freigabe-Frage

Darf dieses Ticket nur Scheibe A liefern, während Scheibe B und die Bestandsaufnahme in Folge-Ticket 3688 wandern?

## Ampel

Ampel: rot
