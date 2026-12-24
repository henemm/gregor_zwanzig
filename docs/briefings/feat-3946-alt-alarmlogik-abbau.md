---
spec_file: docs/specs/fast/feat-3946-alt-alarmlogik-abbau.md
spec_sha256: 1b5b15e1d2b015b815ad9f3f114d7636a1a556a419dde3e88d1448634e529e55
spec_frozen_sha256: 80cbf8b346dd66d37685cf37c48de64be187f2a18b2dd8ecee63767841ca661e
---

# PO-Briefing: feat-3946-alt-alarmlogik-abbau

- **Spec:** docs/specs/fast/feat-3946-alt-alarmlogik-abbau.md
- **Issue:** #3946
- **Erstellt:** 2026-12-24

## Was gebaut wird

Reste der alten Alarmlogik verschwinden, während deine Alarme unverändert wie bisher kommen.

## Definition of Done

Der Umbau ist live, auf der Testumgebung geprüft, und Trips wie Orts-Vergleiche alarmieren wie vorher.

## Wie geprüft wird

Tests vergleichen Alarmverhalten und Trip-Übersicht und prüfen, dass Entferntes fehlt; Test-Alarm und Beginn-Alarm zusätzlich nach Auslieferung.

## Kritische Anmerkungen

- Ein Rest der alten Stufen-Ergänzung bleibt, damit der Test-Alarm der Orts-Vergleiche gleich bleibt.
- Zusätzlich entfällt eine interne Schwellen-Abfrage ohne Oberfläche und ohne Nutzer.
- Die Abschluss-Suche nennt einen im Ticket aufgeführten alten Baustein nicht, obwohl er entfallen soll.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
