---
spec_file: docs/specs/fast/warn-gesundheit-je-land-3835.md
spec_sha256: fcbbb2ac2c741246b2c29acb4c113565762d24146f49a3aa7e654cf3ce2260fe
spec_frozen_sha256: c4c87b8790c15f7f8be69c26400aa9c82b2bc7ef43f15ab5cf643c6ae29db7d7
---

# PO-Briefing: warn-gesundheit-je-land

- **Spec:** docs/specs/fast/warn-gesundheit-je-land-3835.md
- **Issue:** #3835
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Warn-Wächter prüft MeteoAlarm-Länder einzeln, sodass der Ausfall eines Landes gemeldet wird und das Land im Meldetext steht.

## Sichtbare Änderung

- **Heute:** Alle MeteoAlarm-Länder stehen in einem Eintrag. Ein Erfolg in Italien verdeckt den Dauerausfall in Österreich.
- **Danach:** Jedes Land hat einen eigenen Eintrag. Meldung zum Beispiel: „meteoalarm_feed:AT: kein Erfolg seit 5h“.
- **Was wegfällt oder schlechter wird:** Der gemeinsame Sammeleintrag entfällt. Einmalig laufen die Entprell-Zähler der Länder neu an.

## Definition of Done

Fällt ein einzelnes MeteoAlarm-Land aus, meldet der Wächter genau dieses Land mit Namen, während andere Länder unbeanstandet bleiben.

## Wie geprüft wird

Automatische Tests belegen getrennte Länder-Einträge und unveränderte Anbieter; die Meldung selbst prüft die Auswertung gegen eine echte Antwort.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
