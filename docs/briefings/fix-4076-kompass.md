---
spec_file: docs/specs/fast/kompass-metric-format-4076.md
spec_sha256: 602185f61cad13ef48ab468f6e61afe66e94bf936ab0bc7a044d5eafc34bb4ee
spec_frozen_sha256: 5bfbc002e71674bae3a5778c459abfaefbbea13dea42ab9072e4beb032db60b7
---

# PO-Briefing: fix-4076-kompass

- **Spec:** docs/specs/fast/kompass-metric-format-4076.md
- **Issue:** #4076
- **Erstellt:** 2026-12-27

## Was gebaut wird

Windrichtungen werden nur noch an einer Stelle in Himmelsrichtungen umgerechnet, ohne sichtbare Änderung in Mail, SMS und Telegram.

## Definition of Done

Die doppelte Umrechnung ist entfernt, die Zahl der Altlast-Funde sinkt von 223 auf 214, und Wind-Kürzel erscheinen unverändert.

## Wie geprüft wird

Tests vergleichen alle Gradwerte mit einer Handtabelle und prüfen den Fundzähler; die echte Mail-Zustellung auf Staging folgt erst nach dem Deploy.

## Kritische Anmerkungen

- Spec berührt mehr als fünf Dateien; rein mechanisch und vom Ticket so zugeschnitten, nur zur Information.
- Echte Mail-Prüfung (AC-5) erfolgt erst nach Deploy, nicht vor der Freigabe.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
