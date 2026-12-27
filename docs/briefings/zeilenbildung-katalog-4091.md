---
spec_file: docs/specs/fast/zeilenbildung-katalog-4091.md
spec_sha256: 8465a1d1696e147cd32b5b17eb1745df306b093b8aecd2059d6bbd42644f4ae8
spec_frozen_sha256: 25370d37088f6291039edd23dcabc8137b8faf86d14346605c5a4a98290d479d
---

# PO-Briefing: zeilenbildung-katalog-4091

- **Spec:** docs/specs/fast/zeilenbildung-katalog-4091.md
- **Issue:** #4091
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Regeln für Windrichtung, Nacht-Zusammenfassung und Minimum-Hinweis der Trip-Mail wandern in den Katalog, die Ausgabe bleibt identisch.

## Definition of Done

Trip-Mail, Telegram und SMS sehen Zeichen für Zeichen wie vorher aus, und die 13 Ausnahmen sind aus der Ausnahmeliste gestrichen.

## Wie geprüft wird

Eingefrorene Vorher-Ausgaben werden nach dem Umbau verglichen; die Live-Prüfung auf Staging läuft erst nachgelagert und ist noch nicht belegt.

## Kritische Anmerkungen

- Parallele Tickets (#4078, #4079–#4082) ändern dieselben Dateien; die Zahlen der Ausnahmeliste müssen vor dem Merge neu abgeglichen werden.
- Nebenbefund: Der Minimum-Hinweis nennt gefühlte Temperatur und Schneefallgrenze nicht, obwohl sie Minimum zeigen; bleibt unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
