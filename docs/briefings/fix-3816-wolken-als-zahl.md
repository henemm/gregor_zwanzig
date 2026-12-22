---
spec_file: docs/specs/modules/feat_3260_s5_wolken_als_zahl.md
spec_sha256: 5c49872389a2ef19ce2cf71f4dc6780d99bf2d8dd02c9ee6bc93f2486543a1b9
spec_frozen_sha256: 92f2d79583fbdbb1bf5600dfa2f52ae28c4a15ae1d912a5d432821da80763667
---

# PO-Briefing: fix-3816-wolken-als-zahl

- **Spec:** docs/specs/modules/feat_3260_s5_wolken_als_zahl.md
- **Issue:** #3816
- **Erstellt:** 2026-12-05

## Was gebaut wird

Bewölkung steht in Trip-, Orte-, Premium-SMS und Telegram-Kurzform immer als Prozentzahl, zum Beispiel CT70@13, nie als Stufe.

## Definition of Done

Zugestellte Trip-SMS, Premium-SMS und Telegram-Kurznachricht zeigen auf Staging Bewölkung als Zahl, gespeicherte Einstellungen bleiben unverändert, Dokumentation ist nachgezogen.

## Wie geprüft wird

Tests rendern echte SMS und Telegram-Kurzform und prüfen Zahl, Längengrenze und unveränderte Daten; Doku nur per Textprüfung, Telegram-Langform und E-Mail bleiben ungeprüft.

## Kritische Anmerkungen

- Telegram-Langform und E-Mail behalten ihre Wolkenform; die Änderung betrifft nur SMS-Texte und Telegram-Kurzform, so von E2 gedeckt.
- Rund 40 Testdateien werden neu erzeugt; Schutz davor ist nur eine Prüfung, dass sich ausschließlich Wolken-Kürzel ändern.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
