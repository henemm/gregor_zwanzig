---
entity_id: fix_3784_telegram_ausblick_wind_einheitlich
type: bugfix
created: 2026-12-25
updated: 2026-12-25
status: draft
version: "1.0"
supersedes: []
workflow: telegram-wind-einheitlich
tags: [telegram, ausblick, renderer, "#3784"]
---

# Telegram-Ausblick (fester Zweig): einheitliche Windzelle

## Approval

- [x] Approved (Direkt-Weg; Formatentscheidung vom PO an den Tech Lead delegiert, #3784)

## Purpose

Im festen 3-Tages-Ausblick (Telegram, Trip und Orte, ohne Spaltenauswahl) steht die Windzelle in zwei Schreibweisen: über der Ampel-Schwelle das Kürzel `W40@13`, darunter der Rohwert mit Richtung (`SW28`) oder nur die Zahl (`25`). Soll: eine Schreibweise je Spalte, wie Regen nach #3594 und wie die SMS (`W40@13`, ohne Richtung).

## Source

- **File:** `src/output/renderers/narrow.py`, Identifier `_outlook_lines` (fester Zweig, `wind_part`)
- **Zweite Stelle:** `src/output/renderers/email/helpers.py`, `format_trend_tokens` (neues Feld `wind_plain`)

Telegram-Kurzform bleibt inhaltlich gleich zur SMS (ADR-0095): `W`-Präfix, keine Richtung. Mail-Ausblick, SMS und Spaltenauswahl-Zweig bleiben unverändert.

## Estimated Scope

- **LoC:** ca. 6 Quelle
- **Files:** 2 Quelle, Golden-Dateien und Tests
- **Effort:** low

## Implementation Details

1. `format_trend_tokens` liefert zusätzlich `wind_plain` (`f"{wk:g}"`, ohne Richtung).
2. Fester Zweig von `_outlook_lines`: Windzelle immer mit `W`. Über der Schwelle `W{token}` (`W40@13`), darunter `W{wind_plain}` (`W28`).

## Acceptance Criteria

- AC-1: Wind unter der Schwelle steht als `W28`, ohne Richtungskürzel (Test `wind_unter_schwelle_hat_w_praefix_ohne_richtung`).
- AC-2: Fehlt die Richtung, steht ebenfalls `W25` (Test `wind_ohne_richtung_im_rohwert_ebenfalls_w_praefix`).
- AC-3: Über der Schwelle bleibt `W40@13` unverändert (Test `wind_ueber_schwelle_bleibt_kuerzel_mit_uhrzeit`).
