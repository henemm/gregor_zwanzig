---
spec_file: docs/specs/modules/feat_2244_staging_wetter_anker.md
spec_sha256: f6b198a4ae06d37076ee593011ad298230e5144b70447e420e51650d36f976f0
spec_frozen_sha256: 4d4760026d4161c1975a4b56bd87954f9266cb5e7fb3691c2142e484bc783bfa
---

# PO-Briefing: feat-2244-wetter-anker

- **Spec:** docs/specs/modules/feat_2244_staging_wetter_anker.md
- **Issue:** #2244
- **Erstellt:** 2026-11-29

## Was gebaut wird

Auf der Testumgebung lässt sich ein früherer Wetterstand setzen, sodass Abweichungsalarme für Trips und Ortsvergleiche gezielt ausgelöst und geprüft werden können.

## Definition of Done

Auf der Testumgebung kommt nach gesetztem Wetterstand die Alarm-Mail an, bei Abweichung null kommt keine, und in Produktion existiert die Funktion nicht.

## Wie geprüft wird

Automatische Tests belegen alle zwölf Kriterien inklusive Zwei-Nutzer-Trennung; die echte Mail-Zustellung wird zusätzlich auf Staging nachgewiesen, Radar und amtliche Warnungen bleiben ungeprüft.

## Kritische Anmerkungen

- Anker wird relativ zum frischen Wetter gesetzt, nicht mit festen Werten wie im Ticket; dadurch zuverlässig, aber nicht wörtlich umgesetzt.
- Bei Ruhezeit oder anstehendem Briefing gibt es keinen Alarm; der Endpunkt meldet das nur, der Prüfer muss die Zeit wählen.
- Radar-Alarm und amtliche Warnungen sind ausgenommen; die Ticket-Lücke "8 von 12 übersprungen" schließt sich nur für Abweichungsalarme.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
