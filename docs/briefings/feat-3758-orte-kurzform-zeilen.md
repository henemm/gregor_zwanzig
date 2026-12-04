---
spec_file: docs/specs/modules/feat_3758_orte_kurzform_zeilen.md
spec_sha256: 64d4a59cd67c091dd25bb00514248eb5e0599502b50874e13149dc8065174b83
spec_frozen_sha256: b24b6671622a53d1394c77f477c1198d615788cc844dab5b706ace3b87343449
---

# PO-Briefing: feat-3758-orte-kurzform-zeilen

- **Spec:** docs/specs/modules/feat_3758_orte_kurzform_zeilen.md
- **Issue:** #3758
- **Erstellt:** 2026-12-04

## Was gebaut wird

Das Orte-Briefing im Telegram-Kurzstil zeigt je Ort einen Block mit einem Wert pro Zeile statt einer langen Zeile.

## Definition of Done

Auf Staging kommt ein Orte-Briefing mit Telegram-Kurzstil mehrzeilig an, SMS, Premium-SMS, E-Mail und Telegram-Langform bleiben unverändert, Prüfung besteht.

## Wie geprüft wird

Tests belegen gleichen Inhalt wie die SMS, Blockstruktur, Überlauf und Deutsch/Englisch; die Zeilenform prüft die Staging-Zustellung nicht, nur Python-Tests.

## Kritische Anmerkungen

- Orte-Alarme und amtliche Warnungen bleiben bis zu den Folge-Tickets einzeilig; das ist bewusst ausgeklammert.
- Telegram-Text ist pro Blockgrenze ein Zeichen länger als die SMS; bei Telegram-Grenze 4096 ohne Wirkung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
