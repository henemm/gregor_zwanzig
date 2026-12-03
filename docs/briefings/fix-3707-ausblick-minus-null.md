---
spec_file: docs/specs/fast/fix-3707-ausblick-minus-null.md
spec_sha256: a86838674721c7e4ff513ca0d43c89b86511e6751bca3552dc3f42f9777d7d10
spec_frozen_sha256: 73cd37018760cc9816d9a801de93a7d7fc252b875bdc7496dd0d39b57cdf4b1e
---

# PO-Briefing: fix-3707-ausblick-minus-null

- **Spec:** docs/specs/fast/fix-3707-ausblick-minus-null.md
- **Issue:** #3707
- **Erstellt:** 2026-12-03

## Was gebaut wird

Im 3-Tages-Ausblick erscheint bei Temperaturen knapp unter null nie mehr „-0“, sondern „0“.

## Definition of Done

Die Telegram-Nachricht zum Ortsvergleich zeigt im Ausblick für einen Tag mit minus 0,3 Grad „0/7“ statt „-0/7“.

## Wie geprüft wird

Tests prüfen beide Zellenformate und die echte Telegram-Nachricht; die Mail-Ausblicke werden nur über die gemeinsame Formatierung abgedeckt.

## Kritische Anmerkungen

- Ticket-Text konnte hier nicht direkt gelesen werden; Abgleich nur gegen Spec und Auftragsbeschreibung.
- Mail-Ausblick (HTML/Text) hat keinen eigenen Test, nur manuelle Staging-Prüfung der Vergleichsmail.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
