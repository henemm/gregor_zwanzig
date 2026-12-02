---
spec_file: docs/specs/fast/fix-3658-zirkel-import.md
spec_sha256: 48233e50e063916049a244e2159d142b17f01c353ef8f0330148ecf9daa8117a
spec_frozen_sha256: 6896b79d44fa4c72b32633a5c57fd3cebfa3440f9278a47dc3477a6b864db682
---

# PO-Briefing: fix-3658-zirkel-import

- **Spec:** docs/specs/fast/fix-3658-zirkel-import.md
- **Issue:** #3658
- **Erstellt:** 2026-12-01

## Was gebaut wird

Einzeln gestartete Testdateien laden wieder fehlerfrei, ohne dass sich Antworttexte oder Nutzerverhalten ändern.

## Definition of Done

Die drei bisher abbrechenden Testdateien laufen einzeln ohne Ladefehler, und der neue Test für das isolierte Laden ist grün.

## Wie geprüft wird

Ein neuer Test lädt das Modul in frischem Prozess; Gegenprobe und bestehende Antworttext-Tests sichern ab, Nutzerverhalten wird nicht zusätzlich geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
