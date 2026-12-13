---
spec_file: docs/specs/modules/telegram_orte_lesbar_3840.md
spec_sha256: c687b312c4b1fe3b2695441dd4aee97872ec534ff0f3d816c08906befd0bf933
spec_frozen_sha256: 91844c128d6c4b5fad0a8c95dc55f0f2b57eac2e968bcc838a9770fa63b84243
---

# PO-Briefing: telegram-briefing-lesbar-3840

- **Spec:** docs/specs/modules/telegram_orte_lesbar_3840.md
- **Issue:** #3840
- **Erstellt:** 2026-12-12

## Was gebaut wird

Die Telegram-Nachricht je Ort zeigt den Stundenverlauf, einen lesbaren 3-Tages-Ausblick mit deutschen Namen und beschriftete Warnquelle.

## Definition of Done

Auf Staging zugestellte Orte-Nachricht zeigt Stundenverlauf, gedrehten Ausblick und "Warnquelle:"; keine Tabellenzeile über 32 Zeichen, Mail und SMS unverändert.

## Wie geprüft wird

Automatische Tests mit echten Daten prüfen Inhalt, Zeilenbreite, Deutsch/Englisch und Nutzertrennung; das Aussehen auf dem iPhone sichtet nur die Staging-Zustellung.

## Kritische Anmerkungen

- Das Trip-Telegram mit Ausblick-Auswahl ändert seine Ausblick-Form mit, obwohl das Ticket nur Orte nannte (gemeinsamer Baustein).
- Deutsche Namen in der Ausblick-Tabelle sind bewusste Ausnahme von der Kürzel-Regel; Nachtrag zum Architekturbeschluss nötig.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
