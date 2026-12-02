---
spec_file: docs/specs/modules/fix_3645_legende_gruen.md
spec_sha256: caaed5b583bb2d29355d271a2304a92fc3cb8c8b0d37b3f0d19f10e54117d49f
spec_frozen_sha256: 5a6dfd90e0b4d1d0f84ac5f8a54aec797340a0449bd57e13f6e30d613d6014dd
---

# PO-Briefing: fix-3645-legende-gruen

- **Spec:** docs/specs/modules/fix_3645_legende_gruen.md
- **Issue:** #3645
- **Erstellt:** 2026-12-01

## Was gebaut wird

Die Legende der Trip- und Orts-Mail erklärt Grün als „unkritisch / ohne Farbe“, und eine Prüfung sichert Ampel-Grenzwerte ab.

## Definition of Done

Beide HTML-Mails zeigen auf Deutsch und Englisch die neue Grün-Beschriftung, übrige Kanäle bleiben unverändert, alle Tests sind grün.

## Wie geprüft wird

Echt gerenderte Mails und die Vorlagen-Prüfung belegen jede Anforderung; ob die Beschriftung für Wanderer verständlich ist, bleibt ungeprüft.

## Kritische Anmerkungen

- Abweichung: Das Ticket verlangt, den grünen Punkt zu ersetzen; die Spec behält ihn und ergänzt nur den Text.

## Freigabe-Frage

Soll der grüne Punkt in der Legende bleiben, weil grüne Punkte (etwa „kein Gewitter“) wirklich erscheinen, statt zu entfallen?

## Ampel

Ampel: rot
