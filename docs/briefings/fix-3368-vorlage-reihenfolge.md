---
spec_file: docs/specs/modules/fix_3368_vorlage_reihenfolge.md
spec_sha256: e6792b609a961911ed565b0e023fd6dd2073985c94c02c372d2a4016ff764356
spec_frozen_sha256: 4a6aa6d192d48884cac6f0e52f6a2c5c7a9bd3db95bc1ba09429a877dfd8b62c
---

# PO-Briefing: fix-3368-vorlage-reihenfolge

- **Spec:** docs/specs/modules/fix_3368_vorlage_reihenfolge.md
- **Issue:** #3368
- **Erstellt:** 2026-12-01

## Was gebaut wird

Wer im Hub eine Vorlage übernimmt oder zurücksetzt, bekommt auch deren Reihenfolge der Wetterwerte, bei Trip und Orts-Vergleich.

## Definition of Done

Nach Übernehmen oder Zurücksetzen und Speichern stehen Wetterwerte in Mail und Karte in der Reihenfolge der Vorlage; normales Bearbeiten ändert die Reihenfolge nicht.

## Wie geprüft wird

Automatische Tests prüfen jede Anforderung für Trip und Orts-Vergleich; nicht geprüft wird „Eigene Vorlage übernehmen“, das bewusst ausgenommen ist.

## Kritische Anmerkungen

- „Eigene Vorlage übernehmen“ ist ausgenommen; dort bleibt die bisherige Reihenfolge. Im Ticket nicht genannt, daher keine Abweichung.
- Anlegen eines Orts-Vergleichs schreibt jetzt die Vorlagen-Reihenfolge; vom PO am 2026-12-01 ausdrücklich gedeckt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
