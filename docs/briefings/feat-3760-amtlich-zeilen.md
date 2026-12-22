---
spec_file: docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md
spec_sha256: 59a4243772cc52ab2936b69e9bad42f2f128a3b75b7c90932fe14ae251e1a408
spec_frozen_sha256: 86795aed4441f447eae2f7e4cef9a04206289a40aac2cc2b32036dfea393d874
---

# PO-Briefing: feat-3760-amtlich-zeilen

- **Spec:** docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md
- **Issue:** #3760
- **Erstellt:** 2026-12-05

## Was gebaut wird

Amtliche Warnungen und Entwarnungen erscheinen in der kurzen Telegram-Form untereinander, eine Meldung pro Zeile, statt als Textwüste.

## Definition of Done

Eine echte Warnung mit Entwarnung kommt auf Staging mehrzeilig in Telegram an, mit exakt dem Inhalt der SMS; SMS und E-Mail bleiben unverändert.

## Wie geprüft wird

Automatische Tests prüfen Zeilenaufbau, Kürzung, Sprache und unveränderte SMS; die Zustellung auf Staging wird nur im Abnahmelauf geprüft.

## Kritische Anmerkungen

- Ticket verlangt Golden-Freigabe mit Vorher/Nachher; Spec sieht keine vor (Golden enthält keine Telegram-Kurzform), Vorschau nur als Issue-Kommentar.
- Die Zeilenstruktur selbst prüft die Staging-Kanalprüfung nicht, nur Python-Tests.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
