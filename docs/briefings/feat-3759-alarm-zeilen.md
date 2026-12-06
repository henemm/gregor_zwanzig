---
spec_file: docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md
spec_sha256: 4c4e461c742c63d1314ab7cad0012de123208b42c5fbd9dd3ec941e84b468c1f
spec_frozen_sha256: 5473c1f38756933c6a24355362aa1bc134fe826bc0505fe8fe0fddb8d94d76da
---

# PO-Briefing: feat-3759-alarm-zeilen

- **Spec:** docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md
- **Issue:** #3759
- **Erstellt:** 2026-12-05

## Was gebaut wird

Änderungs- und Radar-Alarme erscheinen in der Telegram-Kurzform übersichtlich, ein Wertepaar je Zeile, je Ort ein Block.

## Definition of Done

Ein echter Alarm kommt auf Staging mehrzeilig in Telegram an, inhaltlich gleich der SMS, und SMS, E-Mail und Langform bleiben unverändert.

## Wie geprüft wird

Automatische Tests prüfen Zeilenaufbau, Gleichheit mit der SMS und unveränderte andere Kanäle; die echte Zustellung wird auf Staging geprüft, nicht die Zeilenform.

## Kritische Anmerkungen

- Amtliche Warnung als eigener Alarm bleibt bewusst einzeilig, folgt in Scheibe C (#3760).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
