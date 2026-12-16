---
entity_id: fix_3873_telegram_ausblick_leerzeichen
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: draft
workflow: fix-3873-telegram-leerzeichen
supersedes: []
version: "1.0"
tags: [telegram, trip, ausblick, "#3873", "#3869"]
---

# Trip-Telegram: Leerzeichen vor der Klammer im festen 3-Tages-Ausblick (#3873)

## Approval

- [ ] Approved

## Purpose

Im festen 3-Tages-Ausblick der Trip-Nachricht in Telegram (ohne eigene Ausblick-Auswahl) klebt die Klammer mit dem Spitzenwert an der Uhrzeit: „4 Uhr(mittel · 7 Uhr)“. Künftig steht dort „4 Uhr (mittel · 7 Uhr)“, wie in der Orte-Nachricht und im Trip-Ausblick mit eigener Auswahl.

## Source

- **File:** `src/output/renderers/narrow.py`
- **Identifier:** `_ausblick_tageszeilen`, `_ausblick_html`

Schicht: Python-Core. Kein Go, kein Frontend, kein Datenschema.

Querschnitt: Der Zeilenbau ist für Trip und Orte geteilt, es gibt keine einseitige Neuanlage. Kanäle: nur Telegram-Langform; E-Mail, SMS, Premium-SMS und Telegram-Kurzform bleiben unverändert (dort fehlt das Leerzeichen gewollt, um Zeichen zu sparen). Keine Nutzerdaten bewegt.

## Scope

- **In Scope:** Leerzeichen vor der Klammer in den Tageszeilen des festen 3-Tages-Ausblicks der Trip-Nachricht (Telegram-Langform, DE und EN, Gewitter, Regen, Wind).
- **Out of Scope:** E-Mail, SMS, Premium-SMS, Telegram-Kurzform, Orte-Nachricht, Blitzsymbol, Etappen-Vermerk.

## Estimated Scope

- **LoC:** ~10 App-Code
- **Files:** 1 (dazu Tests und `docs/reference/telegram_format.md`)
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `telegram_blocks.stunde` | function | schreibt `@4` als „ · 4 Uhr“ |
| `narrow._wrap_cells` | function | Umbruch zwischen ganzen Zellen, Breite 56 (#3594) |

## Implementation Details

Die Regel aus `_ausblick_html` (`@4(` wird zu `@4 (`) wird ein gemeinsamer Helfer. `_ausblick_tageszeilen` wendet ihn je Zelle vor Stundenform und Umbruch an, damit die Breite von 56 Zeichen weiter stimmt. Er gilt für alle Werte der Tageszeile: Regen und Wind haben denselben Fehler („R2.0 · 9 Uhr(9.0 · 14 Uhr)“), eine Teilkorrektur ließe zwei Schreibweisen in einer Zeile stehen. Token-Erzeugung und Etappen-Vermerk (`↳`) bleiben unangetastet.

Zwei vorhandene Tests halten die alte Schreibweise fest und werden auf die neue umgestellt: `tests/tdd/test_outlook_day_night_thunder_split.py` (`test_telegram_untouched_still_shows_full_token`) und `tests/tdd/test_3589_tg_ausblick_gewitter_en.py` (`test_f002_fester_zweig_en_tag_gemischter_token_mit_blitz`).

## Expected Behavior

- **Input:** Ausblick-Tage mit Erst- und Spitzenwert, keine Ausblick-Auswahl
- **Output:** Tageszeilen mit Leerzeichen vor der Klammer
- **Side effects:** keine; eine längere Zeile kann eine Zelle früher umbrechen

## Acceptance Criteria

- **AC-1:** Given ein Trip ohne eigene Ausblick-Auswahl und ein Ausblicktag mit Gewitter „leicht“ ab 4 Uhr und „mittel“ um 7 Uhr / When die Telegram-Nachricht des Trips gebaut wird / Then steht im 3-Tages-Ausblick „leicht · 4 Uhr (mittel · 7 Uhr)“, auf Englisch „light · 4:00 (medium · 7:00)“.
  - Test: echte Trip-Nachricht über den Nachrichten-Einstieg bauen, Ausblicktext DE und EN prüfen.

- **AC-2:** Given derselbe Ausblick mit Regen und Wind, deren Spitzenwert später liegt als der erste auffällige Wert / When die Telegram-Nachricht gebaut wird / Then steht auch dort ein Leerzeichen vor der Klammer („R2.0 · 9 Uhr (9.0 · 14 Uhr)“), und in keiner Ausblickzeile klebt eine Klammer an einer Uhrzeit.
  - Test: Ausblick mit drei Wertepaaren, DE und EN.

- **AC-3:** Given eine Tageszeile, die durch das Leerzeichen über 56 Zeichen käme / When der Ausblick gebaut wird / Then bricht sie vor einem ganzen Wert um, kein Wert wird zerrissen und keine Zeile ist länger als 56 Zeichen.
  - Test: Zeile, die ohne Leerzeichen genau 56 Zeichen hat.

- **AC-4:** Given dieselben Wetterdaten / When E-Mail, SMS, Premium-SMS und Telegram-Kurzform gebaut werden / Then sind ihre Texte Zeichen für Zeichen wie vorher, insbesondere ohne Leerzeichen vor der Klammer in SMS, Premium-SMS und Kurzform.
  - Test: vorhandene Kanal-Goldens plus Prüfung des SMS-Tokens `TH:M@14(H@18)`.

## Test Plan

- Neue Kern-Tests (ohne Netz) je AC-1 bis AC-3 gegen die echte Trip-Nachricht, zuerst rot.
- AC-4: vorhandene Kanal-Goldens und Token-Prüfung bleiben unverändert grün.
- Die zwei oben genannten Alt-Tests auf die neue Schreibweise umstellen.
- Nach der Auslieferung auf Staging: Trip-Nachricht in Telegram senden und Ausblick lesen.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, Mutations-Gegenprobe ohne unentdeckte Verfälschung, CI grün.
- Staging-Nachweis in Telegram, Produktion ausgeliefert, Selbsttest Exit 0.
- `docs/reference/telegram_format.md` beschreibt die neue Schreibweise.

## Known Limitations

- Das Blitzsymbol steht im festen Ausblick weiter direkt vor dem Wort („⚡mittel“); das ist nicht Teil dieses Issues.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Schreibweise. Sie hebt nur die Ausnahme „fester Trip-Ausblick unverändert“ aus AC-12 von #3869 auf, wie im Issue beauftragt.

## Changelog

- 2026-12-16: Erstfassung
