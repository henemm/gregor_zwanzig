# Context: fix-3873-telegram-leerzeichen

## Request Summary
Im festen 3-Tages-Ausblick der Trip-Nachricht in Telegram (ohne eigene Ausblick-Auswahl) klebt die Klammer mit der Spitzenstufe an der Uhrzeit: `4 Uhr(mittel · 7 Uhr)`. Soll: `4 Uhr (mittel · 7 Uhr)` wie in der Orte-Nachricht.

## Related Files
| Datei | Relevanz |
|---|---|
| `src/output/renderers/narrow.py` (`_ausblick_tageszeilen`, `_ausblick_html`) | Zeilenbau fester Zweig; `_ausblick_html` setzt das Leerzeichen bisher nur für die Zeilen unter der gedrehten Tabelle |
| `tests/tdd/test_outlook_day_night_thunder_split.py`, `tests/tdd/test_3589_tg_ausblick_gewitter_en.py` | halten die alte Schreibweise fest |
| `docs/reference/telegram_format.md` | Referenz |

## Existing Specs
`docs/specs/modules/telegram_orte_nachpruefung_3869.md` (AC-12: fester Trip-Ausblick damals bewusst unverändert), `fix_3594_ausblick_regen_umbruch.md` (Umbruch nur zwischen ganzen Zellen, Breite 56).

## Analysis
**Type:** Bug. Nachgestellt mit dem echten Renderer: `⚡leicht · 4 Uhr(mittel · 7 Uhr)`, EN `⚡light · 4:00(medium · 7:00)`. Regen und Wind derselben Zeile haben denselben Fehler (`R2.0 · 9 Uhr(9.0 · 14 Uhr)`, `W45 · 9 Uhr(75 · 15 Uhr)`).

**Ursache:** Der Token `leicht@4(mittel@7)` ist in SMS-Form gebaut. `_ausblick_html` (narrow.py) trennt `@4(` zu `@4 (`, `_ausblick_tageszeilen` stellt nur die Stunde um.

**Lösung (gewählt):** dieselbe Trennregel als gemeinsamer Helfer, im festen Zweig je Zelle VOR dem Umbruch, für alle Werte der Zeile.

**Alternative:** Leerzeichen schon in `thunder_cell_telegram` oder `render_threshold_peak_value`. Verworfen: der Token ist mit SMS, Premium-SMS und Kurzform geteilt, und Regen/Wind blieben uneinheitlich. Keine ADR kippt; aufgehoben wird nur die Ausnahme in AC-12 von #3869.

**Risiko:** niedrig, ein Helfer, rund 10 Zeilen, kein Datenschema.
