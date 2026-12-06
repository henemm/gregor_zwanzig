---
spec_file: docs/specs/modules/fix_3776_sommer_trekking_vorlage.md
spec_sha256: aa9271e5953428d5008a6d697c32dabc67a714eefc5c274a6b6020e0642c4e25
spec_frozen_sha256: c49ca9aadb8c26fa88f11f66c474f845a9ce1951cd975271a93432329d759857
---

# PO-Briefing: fix-3776-sommer-trekking-vorlage

- **Spec:** docs/specs/modules/fix_3776_sommer_trekking_vorlage.md
- **Issue:** #3776
- **Erstellt:** 2026-12-04

## Was gebaut wird

Trips mit Profil Sommer-Trekking bekommen ohne eigene Einstellung die Alpen-Trekking-Grundauswahl statt still "Allgemein".

## Definition of Done

Ein Sommer-Trekking-Trip ohne eigene Anzeige-Einstellung zeigt im Reiter Wetter auf Staging die 14 Alpen-Trekking-Metriken, bestehende Tests bleiben grün.

## Wie geprüft wird

Automatische Tests laden echte Trips je Profil und vergleichen die Metriken; Mail- oder SMS-Inhalt selbst wird nicht einzeln geprüft.

## Kritische Anmerkungen

- Keine Migration nötig: Auf Produktion nutzt aktuell kein Trip dieses Profil, die Änderung wirkt nur für künftige Trips.
- Zusatz: Die doppelte Profil-Zuordnung wird zu einer zusammengeführt, Verhalten der Ampel bleibt unverändert und ist getestet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
