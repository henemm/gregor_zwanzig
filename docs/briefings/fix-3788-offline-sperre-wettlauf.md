---
spec_file: docs/specs/modules/fix_3788_offline_sperre_wettlauf.md
spec_sha256: a7badf2ae29afad20aa54e836e74e840178eb39cb5d411c6d6c1fcdc557f7973
spec_frozen_sha256: ac5e0f486c774da30aa06a48bbf80a393c100e8c675534faf43661f4fa06e37e
---

# PO-Briefing: fix-3788-offline-sperre-wettlauf

- **Spec:** docs/specs/modules/fix_3788_offline_sperre_wettlauf.md
- **Issue:** #3788
- **Erstellt:** 2026-12-04

## Was gebaut wird

Ist das Gerät offline, bleibt die App gesperrt, auch wenn eine verspätete Serverantwort eintrifft.

## Definition of Done

Nach Netzverlust bleiben Sperre und Hinweis auf der Trip-Seite bestehen, auch bei verspäteter Antwort, und der bisher zufällig rote Test läuft stabil grün.

## Wie geprüft wird

Automatische Tests belegen Sperre bei offline, Entsperren bei online und einen deterministischen Browser-Ablauf; echte Netzwechsel auf Geräten werden nicht geprüft.

## Kritische Anmerkungen

- Meldet ein Gerät fälschlich offline, bleibt die App bis zur Online-Meldung gesperrt; als bekannte Einschränkung dokumentiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
