---
entity_id: soll_ausblick_gleichlauf_tests
type: tests
created: 2026-12-26
updated: 2026-12-26
status: approved
supersedes: []
version: "1.0"
tags: [tests, validator, ausblick, drift, issue-4016]
---

# Tests: Gleichlauf Ausblick-Handregel und neue Drift-Tests des Handregisters (Issue #4016)

## Freigabe

Freigegeben über die Fast-Spec `docs/specs/fast/validator-soll-konfig-mailtrust-4016.md`
(Issue #4016, Soll Nr. 1/2, AC-2/AC-3). Dieses Dokument benennt die Testfunktionen.

## Purpose

Seit #4016 führt der Prüfer `.claude/hooks/_soll_aus_konfiguration.py` die
Ausblick-Regel (Spec #3122 Nr. 6/7), die Grundauswahl-Tabelle ohne `rows`
(#3237) und die eingeschalteten Briefings von Hand. Die Tests vergleichen
Handregel und Produkt über eine feste Fall-Matrix und die neuen Literale des
Handregisters `.claude/hooks/_soll_register.py` mit dem Produkt.

## Source

- **File:** `tests/test_soll_ausblick_gleichlauf.py`, `tests/test_soll_register_drift.py`
- **Identifier:** Funktionen mit Prefix `test_*`

## Test-Strategie

- Echte Objekte, kein Mock/patch (CLAUDE.md, Test-Politik).
- Fall-Matrix: Trip und Orte; mit/ohne `rows`; Marke `outlook_reports` fehlt/gesetzt/leer;
  nur Morgen/nur Abend/beide/keins eingeschaltet; Ausblick-Haken überall aus;
  Alt-Preset ohne `morning_time` (`daily_evening`, `daily`). Die parametrize-ID nennt den Fall.
- Gegenprobe (AC-3): eine verfälschte Handregel im Speicher (Vorbelegung Morgen statt Abend,
  `evening_enabled`-Vorgabe an, eine feste Ausblick-Spalte weniger) macht den Wächter rot.

## Covered Test Functions

`tests/test_soll_ausblick_gleichlauf.py`:

- `ausblick_je_briefing_gleich_produkt`
- `eingeschaltete_briefings_gleich_produkt`
- `grundauswahl_tabelle_gleich_produkt`
- `fall_matrix_traegt_jeden_ausgang`

`tests/test_soll_register_drift.py` (neu mit #4016):

- `stunden_vorgabe_gleich_produkt_inklusive_folge`
- `ausblick_fest_gleich_produkt_inklusive_folge`
- `trip_email_ampel_gleich_produkt`

### `ausblick_je_briefing_gleich_produkt`

- **Given:** ein Fall der Matrix (Trip-Dict bzw. Orte-Preset)
- **When:** Handregel (`trip_ausblick_briefings`/`orte_ausblick_briefings`) und Produkt (`resolve_outlook_reports` + `outlook_applies` über `grundauswahl`/`resolve_rows`) entscheiden
- **Then:** Ausblick je Briefing (morning/evening) gleich

### `eingeschaltete_briefings_gleich_produkt`

- **Given:** ein Fall der Matrix
- **When:** `trip_briefings_an`/`orte_briefings_an` gegen `trip_enabled_reports`/`resolve_preset_slots`
- **Then:** gleiche eingeschaltete Briefings

### `grundauswahl_tabelle_gleich_produkt`

- **Given:** die display_config, die der Prüfer liest
- **When:** `grundauswahl_tabelle` gegen `placements_aus_grundauswahl`
- **Then:** gleiche Zeilenfolge, Haken je Stelle, Form je Stelle und `outlook_reports`

### `fall_matrix_traegt_jeden_ausgang`

- **Then:** die Matrix enthält Ausblick nur morgens, nur abends, in beiden und in keinem Briefing (Vorbedingung)

### `stunden_vorgabe_gleich_produkt_inklusive_folge`, `ausblick_fest_gleich_produkt_inklusive_folge`, `trip_email_ampel_gleich_produkt`

- **Then:** `STUNDEN_VORGABE` = `HOURLY_DEFAULT_METRIC_IDS`, `AUSBLICK_FEST` = `OUTLOOK_FIXED_METRIC_IDS` (je mit Folge), `TRIP_EMAIL_AMPEL` = `AMPEL_METRIC_IDS`

## Changelog

- 2026-12-26: Angelegt mit #4016
