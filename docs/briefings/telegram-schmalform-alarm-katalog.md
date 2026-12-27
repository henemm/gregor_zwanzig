---
spec_file: docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md
spec_sha256: a15558c4518929ebeabdff74b3af7f38bf8c889d63caaeea6e1dbcf62b8d3e4b
spec_frozen_sha256: 5c419481a4927f726eaec72906b4964336c4db313477ee2bde7c2fe8b41f4dea
---

# PO-Briefing: telegram-schmalform-alarm-katalog

- **Spec:** docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md
- **Issue:** #4094
- **Erstellt:** 2026-12-27

## Was gebaut wird

Nachtwerte, Gewitter-Sonderform und Ampel-Beschriftungen stehen künftig zentral im Katalog; Telegram-Kurzform und Alarm lesen sie dort, Ausgabe bleibt gleich.

## Definition of Done

Die 13 Altfundstellen sind weg, die Ausnahmeliste samt Höchststand ist um 13 gesenkt, und alle Nachrichten gleichen den eingefrorenen Vorher-Texten Zeichen für Zeichen.

## Wie geprüft wird

Eingefrorene Vorher-Texte (Telegram, Alarm, Deutsch und Englisch) werden Zeichen für Zeichen verglichen; verfälschte Katalogfelder müssen auffallen. SMS und Mail werden nicht eigens verglichen.

## Kritische Anmerkungen

- Die Mail-Prüfung läuft nur auf dem Server; lokal ist sie nicht möglich. Das ist in der Spec benannt.
- Ausnahmelisten-Zahlen gelten relativ zum dann aktuellen Stand; parallele Teilvorhaben können sie verschieben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
