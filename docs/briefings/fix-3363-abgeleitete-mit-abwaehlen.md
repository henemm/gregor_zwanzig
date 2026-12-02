---
spec_file: docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
spec_sha256: 835fa8019888bfeee24240cba4518aa494e6bd19816e29f9336f9168f7d2c6f8
spec_frozen_sha256: a1f2fbb4ae6c451c20c78d6d59d573f63d37c8e37b0fdbe2b6c504caaa0c6306
---

# PO-Briefing: fix-3363-abgeleitete-mit-abwaehlen

- **Spec:** docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
- **Issue:** #3363
- **Erstellt:** 2026-12-02

## Was gebaut wird

Wer Temperatur oder gefühlte Temperatur abwählt, verliert auch Nacht-Tiefst, Tagestief und Tageshoch in Auswahl und Mail.

## Definition of Done

Nach „−" an Temperatur fehlen die mitgelaufenen Größen in Auswahl und Mail, einzeln umgezogene bleiben, und alle Wetter-Reiter-Tests sind grün.

## Wie geprüft wird

Automatische Tests prüfen Trip, gefühlte Temperatur und Orts-Vergleich inklusive echter Mail-Ausgabe; ein eigener Test für den Fall „Nacht-Tiefst einzeln davor" ist nicht benannt.

## Kritische Anmerkungen

- Grenzfall: Zieht jemand eine abgeleitete Größe einzeln direkt hinter die Temperatur, geht sie beim „−" mit. Bewusst akzeptiert.
- Test Plan nennt für AC-2 (einzeln davor bleibt stehen) keinen eigenen Fall ausdrücklich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
