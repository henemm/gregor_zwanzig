---
spec_file: docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
spec_sha256: ef48234760f271e1531712c3ddb1bae8785dd1cdbc01a6822abc27e6d258cb05
spec_frozen_sha256: 16ff1ee6b3aab5f74da114cef2199ac52a07221473f3c1824c2d6d3e871154c5
---

# PO-Briefing: wetter-folge-kennzeichen-3725

- **Spec:** docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
- **Issue:** #3725
- **Erstellt:** 2026-12-25

## Was gebaut wird

Nach dem erfolgreichen Speichern vergisst der Reiter Wetter die Vorlagen-Folge-Markierung, damit später keine alte Folge überschrieben wird.

## Definition of Done

Alle acht Prüfungen sind grün, und im Simulator-Durchlauf bleibt nach Vorlage übernehmen, Speichern und weiterer Änderung die Folge unverändert.

## Wie geprüft wird

Automatische Tests am echten Reiter belegen alle acht Kriterien; die Wirkung ist für Nutzer heute unsichtbar, weil kein anderer Weg die Folge ändert.

## Kritische Anmerkungen

- Das Ticket nennt nur Kennzeichen, Kommentarverweis und Dauertest; die Spec ergänzt zusätzlich einen Satz im Architekturdokument ADR-0109. Unkritisch.
- Reine Vorsorge: Nutzer sehen keine Änderung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
