---
spec_file: docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
spec_sha256: a5fc6f5a92fb65b601e98f6c4f96c9c1e41bd46081af901a4763443d65ffdeaf
spec_frozen_sha256: b5c9179b57a8779a73d7259aa74c29bb5a9d4720eca77d30f421a1f58d5b1241
---

# PO-Briefing: fix-3363-abgeleitete-mit-abwaehlen

- **Spec:** docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
- **Issue:** #3363
- **Erstellt:** 2026-11-30

## Was gebaut wird

Wer die Temperatur abwählt, verliert automatisch auch Nacht-Tiefst, Tagestief und Tageshoch in Auswahl und Mail.

## Definition of Done

Nach „−" an Temperatur oder gefühlter Temperatur fehlen die mitgelaufenen Größen in Auswahl und Mail, einzeln hinzugefügte bleiben, der Orts-Vergleich bleibt unverändert.

## Wie geprüft wird

Automatische Tests prüfen Auswahl und echte Mail-Ausgabe; die Anzeige im Browser auf Staging ist damit nicht geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
