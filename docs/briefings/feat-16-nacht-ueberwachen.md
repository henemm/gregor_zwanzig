---
spec_file: docs/specs/modules/feat_16_nacht_ueberwachen.md
spec_sha256: b0bb4c79eac4acadabd78e3a1bbf0303e7bbea753482a19373391b1b9aacfd3b
spec_frozen_sha256: 063b2668b21ced4c5093cf0602bdb1bd2cd17e929a64fd19e0ea067381d694bd
---

# PO-Briefing: feat-16-nacht-ueberwachen

- **Spec:** docs/specs/modules/feat_16_nacht_ueberwachen.md
- **Issue:** #16
- **Erstellt:** 2026-11-30

## Was gebaut wird

Je Etappe ein Häkchen "Nacht nach dieser Etappe überwachen". Mit Häkchen warnt das System in der Nacht am Etappenziel vor gefährlichem Gewitter, auch während der Ruhezeit, auf allen vier Kanälen.

## Definition of Done

Häkchen bleibt gespeichert, ohne Häkchen ändert sich nichts, mit Häkchen kommt genau eine Warnung pro Gewitter, andere Alarme bleiben in der Ruhezeit still, zwei Nutzer sind getrennt.

## Wie geprüft wird

Automatische Tests mit festen Wetterreihen, Gegenprobe durch gezielte Verfälschung, danach Abnahme auf Staging durch die Mac-Sitzung.

## Kritische Anmerkungen

- Radar-Warnung nachts ist bewusst Folge-Ticket #3607.
- Zeit zwischen 06:00 und Etappenstart bleibt unüberwacht.

## Freigabe-Frage

Keine, PO hat am 2026-11-30 freigegeben.

## Ampel

Ampel: gruen
