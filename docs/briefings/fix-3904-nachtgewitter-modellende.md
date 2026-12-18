---
spec_file: docs/specs/fast/fix-3904-nachtgewitter-modellende.md
spec_sha256: 8b17be2542dbeae959b47be27b893f86a5df788139a1959629600120aca25754
spec_frozen_sha256: 37b9af884431c6c751b0481ef7495094da3f5c38f6b64329206d61fceadb0a49
---

# PO-Briefing: fix-3904-nachtgewitter-modellende

- **Spec:** docs/specs/fast/fix-3904-nachtgewitter-modellende.md
- **Issue:** #3904
- **Erstellt:** 2026-12-18

## Was gebaut wird

Der Trip-Ausblick zeigt ein Abendgewitter auch dann, wenn das Wettermodell schon vor Mitternacht endet.

## Definition of Done

Ein Testbericht mit Modellende 20 Uhr zeigt das Gewitter um 22 Uhr, und die Zahl der Abrufe im Alarmlauf bleibt gleich.

## Wie geprüft wird

Tests mit simuliertem Wetteranbieter prüfen Bericht, Gewitter-Vorschau, Abrufzahl, Zwischenspeicher, Zeitzone und Ausfall; Hand- und Nebenwege sind nicht abgedeckt.

## Kritische Anmerkungen

- Stundenabfrage per Befehl, Prognose-Ansicht und Nachtfenster werden nur gelesen; dieselbe Lücke könnte dort bleiben, dann folgt ein eigenes Issue.
- Pro Etappe und Bericht kann ein zusätzlicher Wetterabruf entstehen, nur bei echter Lücke vor Mitternacht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
