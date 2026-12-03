---
spec_file: docs/specs/modules/feat_3091_tagesfenster_fuer_alles.md
spec_sha256: 759c26676b027296799b592e1692c63697cf660cb880384850a0ef80b7dff393
spec_frozen_sha256: c35ad7a6afadd6f8f90c62bf5a45ae6fe19d6fcd2896576c975d7f69b1f2c297
---

# PO-Briefing: feat-3091-tagesfenster-fuer-alles

- **Spec:** docs/specs/modules/feat_3091_tagesfenster_fuer_alles.md
- **Issue:** #3091
- **Erstellt:** 2026-11-30

## Was gebaut wird

Temperatur, Wolken, Feuchte und Stundentabellen folgen in allen Kanälen dem eingestellten Tagesfenster statt der Gehzeit.

## Definition of Done

Bei Tagesfenster 10 bis 19 zeigen Mail, SMS, Telegram und Premium-SMS dieselben Werte, keine Uhrzeit und Tabellenzeile außerhalb des Fensters.

## Wie geprüft wird

Tests bauen echte Mails, SMS und Telegram-Texte für Grenzfälle wie Fenster nach Etappenende; Live-Versand und Nachtwerte-Änderungen prüfen sie nicht.

## Kritische Anmerkungen

- Die frühere Gehzeit-Aufteilung entfällt vollständig; das ist die ausdrücklich bestätigte Entscheidung vom 30.11.2026, kein Zusatz.
- Nachtwerte und Alarme bleiben unverändert; der Ortsvergleich war schon fensterbasiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
