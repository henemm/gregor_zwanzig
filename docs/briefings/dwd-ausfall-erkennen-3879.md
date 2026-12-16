---
spec_file: docs/specs/modules/fix_3879_dwd_totalausfall.md
spec_sha256: 407db1d2df6ec232463746c2564ba6d6fc8f16e25ea55c348a7c968de9118937
spec_frozen_sha256: b0eeb156a5badb6f707e63f399a3e2b79d5f1f4e2e28c0da1c92797641659fde
---

# PO-Briefing: dwd-ausfall-erkennen-3879

- **Spec:** docs/specs/modules/fix_3879_dwd_totalausfall.md
- **Issue:** #3879
- **Erstellt:** 2026-12-16

## Was gebaut wird

Fällt eine Gewitterquelle komplett aus, springt die Ersatzquelle ein oder der Bericht nennt den Ausfall, und der Betrieb sieht ihn.

## Definition of Done

Bei totem DWD zeigen Mail, Telegram-Langform und Orte-Bericht den Ausfall-Hinweis, und der Betriebsstatus nennt seit wann die Quelle ausfällt.

## Wie geprüft wird

Tests spielen Ausfälle nach (alles 404, hängender Dienst) und Gegenproben ohne Fehlalarm; der Alarm nach 48 Stunden wird separat in einem anderen Repository geprüft.

## Kritische Anmerkungen

- Neuer sichtbarer Hinweistext (de/en) steht nicht im Ticket; englische Berichte zeigen den bestehenden Ersatzquellen-Hinweis heute fälschlich deutsch, wird mitkorrigiert.
- Alarm nach 48 Stunden hängt an separatem Ticket in der Infrastruktur und muss vor dem Deploy ausgeliefert sein.
- Umfang rund zehn Dateien, über der üblichen Grenze von vier bis fünf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
