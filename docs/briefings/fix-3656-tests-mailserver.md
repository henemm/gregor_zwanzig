---
spec_file: docs/specs/modules/egress_guard_kern_mail.md
spec_sha256: 0062169f4c452f6f71eff4deae32c81e2f12964edd12078bdc0414a1ffbe5c2c
spec_frozen_sha256: 8f01981c692776cc42510ecc8e192aa825e4a0c965a683856beac513fa508d6b
---

# PO-Briefing: fix-3656-tests-mailserver

- **Spec:** docs/specs/modules/egress_guard_kern_mail.md
- **Issue:** #3656
- **Erstellt:** 2026-12-01

## Was gebaut wird

Normale Testläufe können sich nicht mehr am echten Mailserver anmelden; nur gekennzeichnete Live-Tests dürfen das weiterhin.

## Definition of Done

Ein Testlauf der betroffenen Dateien zeigt null Verbindungsversuche zum echten Mailserver, und alle Tests sind grün.

## Wie geprüft wird

Neue Tests belegen die Sperre samt Ausnahmen; der Stalwart-Log wird nicht direkt ausgewertet, nur ein Probe-Nachweis.

## Kritische Anmerkungen

- Issue verlangt Abnahme über den Stalwart-Log; die Spec ersetzt das durch Probe-Nachweis plus Log-Blick zum Abschluss.
- Zusätzlich zur verlangten SMTP-Sperre wird auch IMAP (Postfach-Abruf) gesperrt; gleiches Muster, geringes Risiko.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
