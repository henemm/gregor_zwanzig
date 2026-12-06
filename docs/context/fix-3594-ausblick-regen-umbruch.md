# Kontext: fix-3594-ausblick-regen-umbruch (Issue #3594)

## Request Summary
Telegram-3-Tages-Ausblick (Orte, gleicher Zeilenbau auch Trip): Regen steht je nach
Ampel-Lage als Rohwert `1.6mm` oder als Kürzel `R1.8@13` (seit #3710 `R1.8 · 13 Uhr`).
Zusätzlich zerreißt der reine Wort-Umbruch auf 56 Zeichen den Gewitter-Zusatz
(`⚡mittel@13 · CAPE,` / `Blitzdichte`). Soll: eine Schreibweise je Spalte (immer `R`,
Stundenmarke nur bei Ampel-Auffälligkeit), Gewitter-Zusatz bleibt zusammen.

## Root Cause (belegt)
1. `src/output/renderers/narrow.py:803` (fester Zweig von `_outlook_lines`, keine
   Spaltenauswahl `outlook_metrics is None`):
   `precip_part = f"R{pt}" if pt != "-" else (tok["precip_str"] if ... != NO_VALUE else f"R{NO_VALUE}")`
   → unter der Ampel-Schwelle (`precip_token == "-"`) fällt die Zelle auf
   `precip_str` (`"1.6mm"`, aus `email/helpers.py:1041-1045`) ohne `R` zurück; ohne Regen `R–`.
   Drei Formen in einer Spalte: `R1.8@13`, `1.6mm`, `R–`.
2. Umbruch: `narrow.py:819-820` baut die Tageszeile mit Doppel-Leerzeichen und bricht mit
   `_wrap` (Wortgrenzen) um; `comparison.py:_ausblick_tageszeilen` (Orte) fügt die
   Teilzeilen im festen Zweig (`metrics is None`) wieder mit `" "` zusammen, setzt die
   Stundenform (`stunde()`) ein und bricht erneut mit `_wrap` an Wortgrenzen um.
   Der Gewitterteil aus `thunder_cell_telegram` (`thunder_branch.py:243-263`,
   `⚡{token} · {origin}`) wird dabei mitten im Zusatz getrennt.
   Der konfigurierbare Zweig nutzt bereits `_wrap_cells` (#3047 p9: Umbruch nur zwischen
   ganzen Zellen) — das ist das bestehende Muster.

## Related Files
- `src/output/renderers/narrow.py` — `_outlook_lines` (fester Zweig Z. 798-824), `_wrap`, `_wrap_cells`, `_TG_PROSE_WIDTH=56`
- `src/output/renderers/comparison.py` — `_telegram_ausblick`, `_ausblick_tageszeilen` (Orte-Telegram)
- `src/output/renderers/email/helpers.py:986ff` — `format_trend_tokens` (precip_str/precip_token)
- `src/output/renderers/email/thunder_branch.py:243` — `thunder_cell_telegram`
- `src/output/renderers/telegram_blocks.py:30` — `stunde()`

## Existing Patterns
- `_wrap_cells` (#3047 p9) — ganze Zellen, Umbruch nur zwischen Zellen.
- Kürzel-Form `R{wert}` wie Token `R1.8@13` (Trip-SMS/Telegram-Kürzel).

## Dependents / Tests
- Trip-Telegram nutzt denselben festen Zweig (`narrow._outlook_lines`): Referenz
  `tests/fixtures/trip_outlook_reference/telegram_bubble.txt` zeigt dieselbe Mischform
  (`2.5mm`, `R–`) und wird mitgeändert (gewollte Paritäts-Korrektur).
- Bestehende Tests: `tests/tdd/test_3047_p9_ausblick_umbruch.py`,
  `test_s1c4b_ausblick_hervorhebung_folgt_ampel.py`, `test_thunder_origin_outlook.py`,
  `test_3762_ausblick_einheit.py`, `test_einstellung_gleich_mail_trip.py` (Fallliste).
- Mail-Ausblick (`outlook.py`, `compact.py`, `compact_compare.py`) nutzt `precip_str`
  mit Spaltenlabel — NICHT Teil dieses Issues (dort ist die Spalte beschriftet).

## Existing Specs / ADRs
- ADR-0124 Nr. 5 (Roh/Einfach je Stelle), ADR-0095 (Kanal-Parität), ADR-0097 (ein Code Trip/Orte).

## Risks
- Golden-/Referenzdateien des Trip-Telegram-Ausblicks ändern sich (`1.6mm` → `R1.6`).
- Umbruchänderung darf bereits passende Zeilen (≤56) nicht verändern.

## Analysis

**Type:** Bug

**Affected Files:**
- `src/output/renderers/email/helpers.py` (MODIFY) — `format_trend_tokens` liefert zusätzlich `precip_plain` (`f"{pm:g}"` bzw. `NO_VALUE`), Mail-Aufrufer unberührt.
- `src/output/renderers/narrow.py` (MODIFY) — fester Zweig `_outlook_lines`: Regenzelle immer `R…` (`R{token}` / `R{precip_plain}` / `R–`); Tageszeile über `_wrap_cells([Tag, Temp, Regen, Wind, Gewitter])` statt `_wrap` (byte-gleich, wenn ≤56).
- `src/output/renderers/comparison.py` (MODIFY) — `_ausblick_tageszeilen`: kein Sonderweg mehr für `metrics is None` (kein Zusammenfügen mit " " + Wort-Umbruch); Zellen an "  " trennen, `stunde()` je Zelle, dann `_wrap_cells`.
- `tests/fixtures/trip_outlook_reference/telegram_bubble.txt` (MODIFY) — `2.5mm`→`R2.5`, `7.1mm`→`R7.1` (Paritätskorrektur Trip).
- neuer TDD-Test `tests/tdd/test_3594_ausblick_regen_umbruch.py` (CREATE).

**Scope/Risk:** ~25 LoC Quelle in 3 Dateien; Risiko niedrig — Zeilen ≤56 Zeichen bleiben byte-gleich; konfigurierbarer Zweig (Spaltenauswahl) unverändert (dort Label je Zelle, schon `_wrap_cells`).

**Technical Approach:** wie oben; Regen-Rohwert aus `stage["precip_mm"]` über neues Token-Feld, kein Abschneiden von "mm".

**Dependencies:** Trip-Telegram nutzt denselben festen Zweig → Trip-Ausblick wird ebenfalls einheitlich (gewollt, ADR-0097/0095).

**Out of scope (Entscheidung Tech Lead):** Windspalte des festen Zweigs hat dieselbe Mischform (`W40@13` vs. `SW28`); Vereinheitlichung würde die Richtung verlieren oder ein neues Format festlegen → eigenes Folge-Issue. Mail-Ausblick (beschriftete Spalte) bleibt unverändert.

**Open Questions:** keine.
