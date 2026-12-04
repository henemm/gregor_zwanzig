---
spec_file: docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md
spec_sha256: 8a994e73b9f2dfa61068f1ab5b6a27c0c5508d905457ebfa6286f24b452df988
spec_frozen_sha256: 7f553a0eb3757928469c3c359688a1c49cc73f4e996d83b667ff79a21e7c28e4
---

# PO-Briefing: feat-3260-s3c-faerbung-eine-quelle

- **Spec:** docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md
- **Issue:** #3260
- **Erstellt:** 2026-12-04

## Was gebaut wird

Gefühlte Temperatur, UV und Neuschnee erscheinen in Trip-Mail und Orte-Mail überall in der Ampelfarbe, gesteuert aus einer Quelle.

## Definition of Done

Alle drei Größen sind in Trip-Mail, Orte-Übersicht und Orte-Stundenverlauf gefärbt, Sonnenstunden stündlich bleiben ungefärbt, und die Ausnahmeliste ist kleiner geworden.

## Wie geprüft wird

Automatische Tests mit echtem Mail-Erzeuger belegen Farben für zwei Nutzer; auf Staging lässt sich bestimmtes Wetter nicht erzwingen, dort prüfen nur die Validatoren.

## Kritische Anmerkungen

- Bestandsnutzer sehen sofort gefärbte Zellen, auch in Orte-Telegram-Markierungen; das ist von Ihnen gewollt (T4), keine neue Entscheidung.
- Farb-Nachweis auf echter Staging-Mail fehlt; er läuft nur im Kern mit echtem Renderer.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
