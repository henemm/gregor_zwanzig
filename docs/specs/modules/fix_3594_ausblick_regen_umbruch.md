---
entity_id: fix_3594_ausblick_regen_umbruch
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3594-ausblick-regen-umbruch
tags: [telegram, ausblick, renderer, "#3594"]
---

# Telegram-Ausblick: einheitliche Regen-Schreibweise und Umbruch ohne Zerreißen des Gewitter-Zusatzes

## Approval

- [ ] Approved

## Purpose

Im festen 3-Tages-Ausblick (ohne Spaltenauswahl) der Telegram-Nachricht, Orte und Trip, steht Regen je nach Ampel-Lage als Rohwert (`1.6mm`) oder als Kürzel (`R1.8 · 13 Uhr`), und der Wort-Umbruch bei 56 Zeichen zerreißt den Gewitter-Zusatz. Die Spec legt eine Schreibweise je Spalte fest (immer mit `R`) und einen Umbruch nur zwischen ganzen Zellen.

## Source

- **File:** `src/output/renderers/narrow.py`
- **Identifier:** `_outlook_lines` (fester Zweig, `outlook_metrics is None`), `_wrap_cells`
- **Zweite Stelle:** `src/output/renderers/comparison.py`, `_ausblick_tageszeilen` (Orte-Telegram)
- **Dritte Stelle:** `src/output/renderers/email/helpers.py`, `format_trend_tokens` (neues Feld `precip_plain`)

Schicht: Python-Core (`src/output/renderers/`). Go-API und Frontend sind nicht betroffen.

Querschnitts-Prüfpunkte:

- **Trip/Ortsvergleich-Teilung:** Beide Kontexte nutzen denselben Zeilenbau (`narrow._outlook_lines`, ADR-0097); die Änderung gilt für beide, keine neue Komponente mit Pendant.
- **Mandantentrennung:** Keine Nutzerdaten werden bewegt; der Test läuft dennoch mit zwei verschiedenen Nutzern über den echten Versandweg (Transport-Mitschrift, Muster `tests/tdd/test_3047_p9_ausblick_umbruch.py`).
- **Kanäle:** Betroffen ist nur Telegram (Orte und Trip). E-Mail-Ausblick (Spalte beschriftet), SMS und Premium-SMS bleiben unverändert; der Inhalt ist weiterhin kanalgleich, nur die Telegram-Form wird vereinheitlicht (ADR-0095).

## Estimated Scope

- **LoC:** ca. 25 Quelle, ca. 120 Test
- **Files:** 5
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `narrow._wrap_cells` | function | Umbruch nur zwischen ganzen Zellen (Muster aus #3047 p9) |
| `narrow._wrap`, `_TG_PROSE_WIDTH=56` | function/const | Breite 56 bleibt; Wort-Umbruch entfällt im festen Zweig |
| `email/helpers.format_trend_tokens` | function | liefert `precip_token`, `precip_str`; neu `precip_plain` |
| `email/thunder_branch.thunder_cell_telegram` | function | Gewitter-Zelle `⚡{token} · {origin}` |
| `telegram_blocks.stunde()` | function | Stundenform (`13 Uhr` / EN `13:00`) |
| ADR-0124 Nr. 5, ADR-0095, ADR-0097 | ADR | Roh/Einfach je Stelle, Kanal-Parität, ein Code für Trip/Orte |

## Implementation Details

1. `format_trend_tokens` liefert zusätzlich `precip_plain` (`f"{pm:g}"` bzw. `NO_VALUE`). Bestehende Mail-Aufrufer ignorieren das Feld.
2. Fester Zweig von `_outlook_lines`: Regenzelle immer mit `R`. Über der Ampel-Schwelle `R{token}` mit Stundenmarke, darunter `R{precip_plain}` ohne `mm` und ohne Stunde, ohne Regen `R–`.
3. Tageszeile wird als Zellenliste `[Tag, Temperatur, Regen, Wind, Gewitter]` über `_wrap_cells` umbrochen statt per `_wrap`. Passt die Zeile in 56 Zeichen, ist das Ergebnis byte-gleich zum Ist-Stand.
4. `_ausblick_tageszeilen` (comparison.py): kein Sonderweg mehr für `metrics is None`. Die Zellen werden an Doppel-Leerzeichen getrennt, `stunde()` je Zelle angewandt, dann `_wrap_cells`. Der Gewitter-Zusatz bleibt Teil seiner Zelle.
5. Referenzdatei `tests/fixtures/trip_outlook_reference/telegram_bubble.txt`: `2.5mm` wird `R2.5`, `7.1mm` wird `R7.1` (gewollte Paritätskorrektur).
6. Konfigurierbarer Zweig (Spaltenauswahl, Label je Zelle) und Mail-Ausblick bleiben unverändert.

## Expected Behavior

- **Input:** Ausblick-Tage mit Regen unter Schwelle, über Schwelle, ohne Regen, mit Gewitter und Auslöser-Zusatz.
- **Output:** Regenzelle `R1.6` / `R1.8 · 13 Uhr` (EN `· 13:00`) / `R–`; Gewitter-Zelle unzerrissen; Zeilen höchstens 56 Zeichen, außer eine einzelne Zelle ist selbst länger.
- **Side effects:** Referenzdatei des Trip-Telegram-Ausblicks ändert sich.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Telegram-Ausblick ohne Spaltenauswahl mit einem Tag unter der Regen-Ampel-Schwelle (1,6 mm) / When die Nachricht in Deutsch gebaut wird / Then steht die Regenzelle als `R1.6` ohne `mm` und ohne Stundenmarke
  - Test: Echter Render der Orte-Nachricht, geprüft wird die Regenzelle der Tageszeile (kein `mm`, Präfix `R`).

- **AC-2:** Given ein Tag über der Regen-Ampel-Schwelle mit Spitzenstunde 13 Uhr / When die Orte-Nachricht in Deutsch bzw. Englisch gebaut wird / Then steht die Zelle als `R1.8 · 13 Uhr` bzw. `R1.8 · 13:00`
  - Test: Render DE und EN, Regenzelle enthält Wert und Stundenform der jeweiligen Sprache.

- **AC-3:** Given ein Tag ohne Regen / When der feste Ausblick gebaut wird / Then steht die Regenzelle als `R–`, und alle Tage einer Nachricht zeigen ausschließlich Regenzellen mit `R`-Präfix
  - Test: Render mit gemischten Tagen (kein Regen, wenig, viel); jede Tageszeile enthält genau eine Zelle `R…`, nirgends ein nacktes `…mm`.

- **AC-4:** Given ein Trip-Telegram-Ausblick im festen Zweig / When die Nachricht gebaut wird / Then gilt dieselbe Regenschreibweise wie bei Orten, und die Referenz `telegram_bubble.txt` zeigt `R2.5` und `R7.1` statt `2.5mm` und `7.1mm`
  - Test: Trip-Render gegen die angepasste Referenzdatei, zusätzlich Gleichheit der Regenzellen zwischen Trip und Orte bei gleichen Eingaben.

- **AC-5:** Given ein Tag mit Gewitter und Auslöser-Zusatz (`⚡mittel · 13 Uhr · CAPE, Blitzdichte`), dessen Zeile länger als 56 Zeichen wird / When die Nachricht gebaut wird / Then steht die komplette Gewitter-Zelle auf einer Zeile, und der Umbruch liegt nur vor der Zelle
  - Test: Render mit langem Auslöser-Zusatz; kein Zeilenende zwischen `CAPE,` und `Blitzdichte`, die Zelle erscheint als ein zusammenhängender Text.

- **AC-6:** Given beliebige Tageszeilen des festen Ausblicks / When die Nachricht gebaut wird / Then ist keine Zeile länger als 56 Zeichen, es sei denn eine einzelne Zelle ist selbst länger
  - Test: Über mehrere Fixtures wird die maximale Zeilenlänge geprüft, Ausnahme nur bei Einzelzelle über 56 Zeichen.

- **AC-7:** Given Tageszeilen, die schon vorher in 56 Zeichen passten / When die Nachricht nach der Änderung gebaut wird / Then ist die Zeile Zeichen für Zeichen gleich zum bisherigen Ergebnis (soweit sie keine Regenzelle unter Schwelle enthält)
  - Test: Zeilen ohne Regenzelle unter Schwelle werden gegen das bisherige Ergebnis verglichen.

- **AC-8:** Given der Ausblick mit Spaltenauswahl (Label je Zelle) und der E-Mail-Ausblick / When die Nachrichten gebaut werden / Then bleiben beide unverändert (weiterhin Label je Zelle bzw. beschriftete Spalte mit `mm`)
  - Test: Bestehende Tests `test_3047_p9_ausblick_umbruch`, `test_s1c4b_ausblick_hervorhebung_folgt_ampel`, `test_thunder_origin_outlook`, `test_3762_ausblick_einheit`, `test_einstellung_gleich_mail_trip` bleiben grün.

- **AC-9:** Given zwei verschiedene Nutzer mit je eigenen Orten und Wetterwerten / When die Orte-Nachricht über den echten Versandweg (Transport-Mitschrift) gesendet wird / Then enthält jede Mitschrift die einheitlichen Regenzellen und den unzerrissenen Gewitter-Zusatz nur mit den Werten des jeweiligen Nutzers
  - Test: Zwei Nutzer, Versand über das Transport-Protokoll wie in `test_3047_p9_ausblick_umbruch.py`; Mitschriften werden pro Nutzer geprüft.

## Scope

- **In:** fester Telegram-Ausblick (ohne Spaltenauswahl) für Orte und Trip: Regenzelle immer `R…`, Tageszeile wird nur zwischen ganzen Zellen umbrochen.
- **Out:** Windspalte (Folge-Issue #3784), Ausblick mit Spaltenauswahl, E-Mail-Ausblick, SMS/Premium-SMS.

## Test Plan

- Neuer Kern-Test `tests/tdd/test_3594_ausblick_regen_umbruch.py` (deterministisch, ohne Netz, ohne Mock): AC-1 bis AC-7 und AC-9 über den echten Renderpfad bzw. die Transport-Mitschrift, zwei Nutzer, DE und EN.
- Referenz `tests/fixtures/trip_outlook_reference/telegram_bubble.txt` angepasst (AC-4).
- Regression (AC-8): `test_3047_p9_ausblick_umbruch`, `test_s1c4b_ausblick_hervorhebung_folgt_ampel`, `test_thunder_origin_outlook`, `test_3762_ausblick_einheit`, `test_einstellung_gleich_mail_trip`, `test_telegram_briefing_zweisprachig` grün.
- Staging: `/e2e-verify` mit echtem Orte-Telegram-Versand.

## Definition of Done

- Alle ACs durch Tests belegt, neue Tests vorher rot, danach grün.
- Bestehende Ausblick-Tests und Goldens grün, CI (6 Checks) grün.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- Staging-Abnahme bestanden, Livegang mit Selftest Exit 0, Issue #3594 geschlossen.

## Known Limitations

- Windspalte des festen Zweigs hat dieselbe Mischform (`W40@13` gegenüber `SW28`); Vereinheitlichung würde die Richtung verlieren oder ein neues Format festlegen, daher eigenes Folge-Issue #3784.
- Der Mail-Ausblick bleibt unverändert, weil die Spalte dort beschriftet ist.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Umsetzung innerhalb bestehender Entscheidungen (ADR-0124 Nr. 5, ADR-0095, ADR-0097); es wird kein Beschluss geändert, nur eine Inkonsistenz der Schreibweise behoben.

## Changelog

- 2026-12-04: Initial spec created (Issue #3594)
