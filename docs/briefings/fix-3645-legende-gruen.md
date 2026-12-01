---
spec_file: docs/specs/modules/fix_3645_legende_gruen.md
spec_sha256: 59e37b754b24f825a77f44111057b393cb7dae794869823ab5af56c57877eebb
spec_frozen_sha256: 176cc806c3a7523497341c8d8efcc612163ae039dd08d169649f86f26c805338
---

# PO-Briefing: fix-3645-legende-gruen

- **Spec:** docs/specs/modules/fix_3645_legende_gruen.md
- **Issue:** #3645
- **Erstellt:** 2026-12-01

## Was gebaut wird

Die Legende der Trip- und Orts-Mail erklärt Grün als „unkritisch / ohne Farbe“, und eine Prüfung sichert die Ampel-Grenzwerte ab.

## Definition of Done

Beide HTML-Mails zeigen in Deutsch und Englisch die neue Grün-Beschriftung, SMS, Telegram und Klartext bleiben unverändert, die Prüfung ist grün.

## Wie geprüft wird

Echt gerenderte Mails und die Vorlagen-Prüfung belegen jede Anforderung; ob die Beschriftung für Wanderer verständlich ist, bleibt ungeprüft.

## Kritische Anmerkungen

- Abweichung: Das Ticket verlangt, den grünen Punkt zu ersetzen; die Spec behält ihn und ergänzt nur den Text.
- Zusatz: Nachttemperatur (#3650) steht als dritte befristete Ausnahme in der Prüfung, im Ticket nicht genannt.

## Freigabe-Frage

Soll der grüne Punkt in der Legende bleiben, weil grüne Punkte (etwa „kein Gewitter“) wirklich erscheinen, statt wie im Ticket zu entfallen?

## Ampel

Ampel: rot
