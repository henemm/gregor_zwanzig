---
spec_file: docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md
spec_sha256: 6c41581e97c83aa5c6582f79abe6f10fcd5da4433316d12c9affb6535f205960
spec_frozen_sha256: 894937705f469942248dff9b8d5c5709cbad9d66a76ae3dd789b77387efb6c6e
---

# PO-Briefing: wertebereiche-speicherung-entfernen

- **Spec:** docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md
- **Issue:** #3741
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein ungenutzter alter Speicherweg für Wertebereiche im Orte-Vergleich wird samt Tests entfernt; Nutzer merken nichts.

## Definition of Done

Wertebereiche speichern im Orte-Vergleich wie bisher, auch beim Reiterwechsel, und der alte Speicherweg samt Tests ist verschwunden.

## Wie geprüft wird

Ein neuer Löschnachweis und bestehende Tests belegen die Entfernung; der Reiterwechsel-Nachweis erfolgt erst nach Deploy per manuellem Staging-Durchgang.

## Kritische Anmerkungen

- Nachtrag löscht zusätzlich eine weitere ungenutzte Datei (Metrik-Reihenfolge) samt Testfällen; dafür gibt es kein eigenes Akzeptanzkriterium.
- Umfang rund 23 Dateien plus Nachtrag; Spec begründet: reine Löschung nicht teilbar.
- Bei umgebauten Tests ist der Wegfall je Fall nur im Commit belegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
