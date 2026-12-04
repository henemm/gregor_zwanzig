---
spec_file: docs/specs/modules/i18n_umlaut_pruefen_3592.md
spec_sha256: ffb18eb6d52a0cf81707a22c714600e12251ec3f609675681e8250f270f98233
spec_frozen_sha256: cb4b5157814858210df14a3bcc0a873477450166618cc1f7130945f74bac9fa1
---

# PO-Briefing: fix-3592-pruefen-umlaut

- **Spec:** docs/specs/modules/i18n_umlaut_pruefen_3592.md
- **Issue:** #3592
- **Erstellt:** 2026-12-04

## Was gebaut wird

Deutsche Hinweise in Telegram, Mail und Antworten zeigen „prüfen“ und „ausgeführt“ mit echten Umlauten statt Ersatzschreibung.

## Definition of Done

Die vier deutschen Texte enthalten Umlaute, Englisch und SMS bleiben unverändert, alle Tests sowie Staging-Prüfung sind grün, das Issue ist geschlossen.

## Wie geprüft wird

Tests erzeugen Telegram, Mail und Antworten real und prüfen den Wortlaut; Englisch und SMS werden gegen den bisherigen Stand verglichen.

## Kritische Anmerkungen

- Zusatz zum Ticket: In der Fehlerantwort wird auch „ausgeführt“ korrigiert; gleicher Satz, gleiche Art Fehler.
- Weitere Ersatzschreibungen („für“, „später“ …) bleiben bewusst bestehen, separat als Nebenbefund erfasst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
