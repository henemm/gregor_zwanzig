---
spec_file: docs/specs/modules/fix_2902_radar_validator_ortsname.md
spec_sha256: 19d610f44cf08a6abfdb2262d9fb772bdfab452e8a8308b1b573c2bafbfa47d8
spec_frozen_sha256: 3d93358c0a8db5633f7d611b8492a1ebd7a94648d0bcf969e3df8784e5b95336
---

# PO-Briefing: fix-2902-radar-validator-ortsname

- **Spec:** docs/specs/modules/fix_2902_radar_validator_ortsname.md
- **Issue:** #2902
- **Erstellt:** 2026-12-01

## Was gebaut wird

Der Prüfwächter für Regen-Alarm-Mails erkennt Ortsvergleich-Mails mit Ortsnamen künftig als gültig, statt sie fälschlich abzulehnen.

## Definition of Done

Echt zugestellte Ortsvergleich-Regen-Alarm-Mails (ein und zwei Orte, Deutsch und Englisch) bestehen den Wächter, Mails ohne Ortsbezug fallen weiterhin durch.

## Wie geprüft wird

Tests mit echt gebauten Mails belegen Annahme und Ablehnung; die Echtzustellung samt Cooldown-Hinweis wird erst in der Abschlussprüfung nachgewiesen.

## Kritische Anmerkungen

- Zusätzlich gebaut: ein neuer Test-Versandweg für Ortsvergleich-Alarme, nötig für die verlangte Nachprüfung des Cooldown-Hinweises; keine Produktwirkung.
- Der Cooldown-Hinweis an der echt zugestellten Mail wird erst live geprüft, nicht in den automatischen Tests.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
