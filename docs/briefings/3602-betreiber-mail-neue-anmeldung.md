---
spec_file: docs/specs/modules/neue_anmeldung_betreiber_mail.md
spec_sha256: 88f2810de4582fb4b2d4c3fe31bd2f2266a1761963dbc25ed3fedcb9950d7cf0
spec_frozen_sha256: 5faebf0fc836a595040ffe42eb6535b709fed18faeab4590b4c8e4f507308428
---

# PO-Briefing: 3602-betreiber-mail-neue-anmeldung

- **Spec:** docs/specs/modules/neue_anmeldung_betreiber_mail.md
- **Issue:** #3602
- **Erstellt:** 2026-11-30

## Was gebaut wird

Der Betreiber bekommt bei jedem neuen Nutzerkonto automatisch eine Mail mit Adresse, Anmeldeweg und Uhrzeit, Testkonten ausgenommen.

## Definition of Done

Eine Registrierung auf Staging erzeugt genau eine Betreiber-Mail, ein Testkonto keine; danach ist Prod deployt und der Selftest bestanden.

## Wie geprüft wird

Automatisierte Tests über alle vier Anmeldewege belegen Mail, Testkonto-Ausnahme und Fehlerfall; ob die Mail real im Postfach landet, zeigt nur der Staging-Lauf.

## Kritische Anmerkungen

- Staging muss vor dem Deploy auf eine Test-Betreiberadresse umgestellt werden, sonst bekommt der echte Betreiber Testmails.
- Zusatz: Die Mail nennt auch die Nutzersprache, die nicht verlangt war; harmlos.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
