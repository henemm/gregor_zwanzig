---
spec_file: docs/specs/modules/feat_3888_gewitter_kurzform.md
spec_sha256: 97b1107726e4ae6a43005167a3216dcf5ca1d5da9fc935e3331c644ee9694719
spec_frozen_sha256: 03f32d118405c91d02deb7ea0eff4055ebfd622c98d9d3aecaeb388abdaf932d
---

# PO-Briefing: gewitter-kurzform-3888

- **Spec:** docs/specs/modules/feat_3888_gewitter_kurzform.md
- **Issue:** #3888
- **Erstellt:** 2026-12-17

## Was gebaut wird

SMS, Premium-SMS und Telegram-Kurzform zeigen fehlende Gewitterdaten durch ein Fragezeichen am Gewitterwert, etwa `TH:?`.

## Definition of Done

Bei ausgefallener Gewitterquelle tragen alle drei Kurzformen und die Orte-Berichte das Fragezeichen, die SMS bleibt höchstens 160 Zeichen lang, auf Staging belegt.

## Wie geprüft wird

Automatische Tests mit den echten Formatierern decken jede Anforderung ab; die Zustellung prüft nur ein Staging-Lauf mit erzwungenem Ausfall.

## Kritische Anmerkungen

- Nebenwirkung: Die Kurzform kennzeichnet fehlende Gewitterdaten der Folge-Etappe, die Mail tut das nicht.
- Von dir bewusst akzeptiert: Bei abgewählter Gewitter-Metrik erscheint kein Hinweis.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
