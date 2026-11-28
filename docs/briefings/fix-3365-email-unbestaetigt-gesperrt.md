---
spec_file: docs/specs/modules/fix_3365_email_unbestaetigt_gesperrt.md
spec_sha256: d7cf6560a8a6a02f7193e31de26654d4af3194fda2ba8e1df7cf0b352e5822ce
spec_frozen_sha256: 28ba217e8c93e36fb22b7e0e141f85c1f08f7a421c78417e294be217736a28dd
---

# PO-Briefing: fix-3365-email-unbestaetigt-gesperrt

- **Spec:** docs/specs/modules/fix_3365_email_unbestaetigt_gesperrt.md
- **Issue:** #3365
- **Erstellt:** 2026-11-28

## Was gebaut wird

Bei unbestätigter E-Mail-Adresse ist der E-Mail-Kanal im Reiter Zustellung gesperrt und verweist auf die Bestätigung im Konto.

## Definition of Done

Der frühere Testfall läuft ohne Vorbehalt grün, und auf Staging ist die E-Mail-Zeile bei unbestätigter Adresse gesperrt, bei bestätigter bedienbar.

## Wie geprüft wird

Automatische Tests und ein Browser-Test auf Staging zeigen Sperre, Zähler und Zwei-Nutzer-Trennung; tatsächlicher Mailversand wird nicht neu getestet.

## Kritische Anmerkungen

- Bestandsnutzer mit unbestätigter Adresse und eingeschaltetem E-Mail-Briefing sehen künftig die Warnung „keine Briefing-Kanäle“; heute kommt dort ohnehin nichts an.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
