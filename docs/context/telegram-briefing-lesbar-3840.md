# Context: Telegram-Briefing lesbarer + stündliche Übersicht (#3840)

## Request Summary
PO-Wunsch 2026-12-12: Telegram-Briefing (Ausschnitt im Issue) ist auf dem Handy schwer lesbar und es fehlt die stündliche Übersicht, die die Mail hat (ADR-0095 Kanal-Parität).

## Welche Nachricht ist betroffen?
Der Screenshot ist eindeutig die **Orte-Nachricht** (Steckbrief je Ort, `render_compare_telegram`), nicht das Trip-Briefing:
- „💧 Taupunkt Ø 6°C“ = Zeile aus „Weitere Werte“ im aufklappbaren Block
- „ohne Wert: Sicht min“ = `vergleich.telegram.ohne_wert` (nur Orte, #3756)
- „3-Tages-Ausblick“ mit `Label: Wert`-Zellen = konfigurierter Ausblick-Zweig (`narrow._outlook_lines`, Spaltenauswahl)
- „MeteoAlarm“ = Quellenzeile der amtlichen Warnung (`_telegram_warn_zeilen` → `quellen`)
- „Einzelne Wetterwerte von Ersatzmodell …“ = `build_fallback_lines`

Trip-Briefing (rich) hat bereits je Segment eine stündliche `<pre>`-Tabelle (Golden `tests/golden/telegram_briefing/briefing_normalstil.de.txt`). Dem **Orte-Telegram fehlt** der Stundenverlauf ganz; die Orte-Mail hat ihn je Ort („STUNDENVERLAUF“, `render_comparison_text` Z. ~346–430, Zellen über `hour_cell_texts`).

## Related Files
| Datei | Relevanz |
|---|---|
| `src/output/renderers/comparison.py:768` `render_compare_telegram` | Einstieg Orte-Telegram, `[Kopf, Ort_1..n]` |
| `comparison.py` `_telegram_ort_nachricht`, `_telegram_wertzeilen`, `_telegram_ausblick`, `_telegram_warn_zeilen` | Aufbau Steckbrief, aufklappbarer Rest |
| `comparison.py:~346–430` (Klartext-Mail) | Stundenverlauf je Ort: `_visible_hour_metrics`, `_should_merge_wind_dir`, `hour_cell_texts`, `hourly_block_visible` |
| `src/output/renderers/narrow.py:861` `_outlook_lines`, `:926` `_ausblick_tageszeilen` | EIN Zellenbau Ausblick für Trip+Orte; Umbruch bei `_TG_PROSE_WIDTH=56` |
| `narrow.py:83` `_TG_TABLE_WIDTH = 32`, `:166` `_narrow_table` | Schmale `<pre>`-Tabelle (Zeit + Metriken), iPhone-tauglich — Vorbild für Stunden-Tabelle |
| `narrow.py:1278` `_segment_bubbles` | Trip-Stundentabelle je Segment |
| `src/output/renderers/telegram_blocks.py` | Bausteine `wert_zeile`, `pre_tabelle`, `aufklappbar` |
| `src/services/compare_briefing_aufbau.py:250` `compare_kanaltexte_rendern` | Aufrufer (Versand + Vorschau), liefert `opts.hourly_*` bisher nicht an Telegram |
| `src/output/renderers/compare_hourly_metric_ids.py` | Auflösung Stundenverlauf-Auswahl (eine Quelle) |
| `src/output/channels/telegram.py` | Versand, 4096 Zeichen je Nachricht, `_truncate_html` |

## Ursachen der schlechten Lesbarkeit
1. Ausblick im konfigurierten Zweig = Fließtext `Label: Wert` je Tag, auf 56 Zeichen umbrochen; im `<pre>` auf dem iPhone sind ~32 Zeichen sichtbar → Umbruch mitten im Wertepaar (`CldLow:` / `98%`). Tage optisch nicht getrennt.
2. Englische Kürzel außerhalb echter Tabellen (#3705: PO 02.12. „Tabelle → Kürzel bleiben, sonst deutsch“).
3. Leere Werte `—` belegen Platz; „ohne Wert“ zusätzlich.
4. Quellenzeile „MeteoAlarm“ ohne Beschriftung.

## Existing Patterns
- Trip: Stunden-`<pre>`-Tabelle mit Kürzel-Kopf (`Zt T W G R TH VS FZ`), Breite 32, Kappung >7 Metriken mit Hinweis `allgemein.telegram_limit.*`.
- Trip-Ausblick fester Zweig: eine Zeile je Tag im `<pre>` (`Fr 30.10.  5.0/15.0°C  R–  NW20.0  ⚡–`).
- Compare-/Trip-Code-Teilung (CLAUDE.md, #1170): keine neue Komponente mit Pendant → Stundentabelle der Orte soll den Trip-Baustein `_narrow_table` nutzen.

## Dependencies / Overlaps
- #3705 (Deutsch statt Rain/Gust/Thdr im Fließtext) — überschneidet sich direkt; bei Tabellenform erledigt sich das Fließtext-Problem für den Ausblick.
- #3784 (Windspalte fester Zweig uneinheitlich) — gleicher Code `_outlook_lines`.
- ADR-0134 (Orte-Telegram je Ort), ADR-0136 (Trip erste Nachricht), ADR-0095 (Parität), ADR-0042/0104 (Kürzel in Tabellen), ADR-0124 (Was steht wo).
- Golden `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt`, `tests/golden/telegram_briefing/` → ändern sich, PO-Freigabe nötig.

## Risks & Considerations
- 4096 Zeichen je Ort-Nachricht: Stundentabelle (z. B. 13 Stunden × 32 Zeichen ≈ 450 Zeichen) passt; bei vielen Metriken Kappung auf 7 Spalten wie Trip.
- Vorschau == Versand (#2983): beide Pfade laufen über `compare_kanaltexte_rendern`.
- Mehrere Kanäle betroffen? Nur Telegram rich; Kurzform (SMS-Text) unverändert.
- Trip-Ausblick nutzt denselben `_ausblick_tageszeilen` → eine Änderung der Ausblick-Form wirkt auch auf Trip (gewollt: gleiche Lesbarkeit).
- Mail-Validatoren unberührt (nur Telegram); Staging-Prüfung via `.claude/tools/staging_kanal_pruefen.py`.

## Analysis

### Type
Feature (Lesbarkeit + fehlender Inhalt, Kanal-Parität ADR-0095).

### Befund mit echten Daten (Innsbruck, 13.12.2026)
- Heute-Ausgabe reproduziert den Screenshot exakt: `_telegram_ausblick` setzt `_ausblick_tageszeilen` (Label:Wert-Zellen, Umbruch 56) in `pre_tabelle`; iPhone zeigt ~32 Zeichen → Umbruch mitten im Wort.
- Der Stundenverlauf fehlt im Orte-Telegram vollständig; Mail nutzt `_visible_hour_metrics` + `hour_cell_texts` (Vorgabe 9 Werte: T TF W G R UV TH R% VS).
- Mit Mail-Zellkette (`hour_cell_texts`, `html=False`) und Tabellen-Kürzeln passt der Stundenverlauf mit 8 Spalten in 29 Zeichen; Spalten ganz ohne Wert (hier Sicht) entfallen.
- Ausblick gedreht (Zeile je Wert, Spalte je Tag) passt mit 17 Werten in 28 Zeichen.

### Vorschau
`docs/artifacts/telegram-briefing-lesbar-3840/vorschau.html` (+ `-hell.png`, `-dark.png`), im Issue eingebettet (Kommentar 7656278848).

### Affected Files (geschätzt)
| Datei | Änderung |
|---|---|
| `src/output/renderers/comparison.py` | MODIFY: Stunden-Tabelle in `_telegram_ort_nachricht`, Quellenzeile beschriftet, hourly-Parameter in `render_compare_telegram` |
| `src/output/renderers/narrow.py` | MODIFY: `_ausblick_tageszeilen` (Auswahl-Zweig) als gedrehte Tabelle bzw. Tageszeilen-Gruppen; geteilt mit Trip |
| `src/services/compare_briefing_aufbau.py` | MODIFY: `opts.hourly_metrics/hourly_enabled/hourly_metric_formats` an Telegram |
| i18n-Katalog (DE/EN) | MODIFY: „Stundenverlauf", „Warnquelle", Kurznamen der Ausblick-Zeilen |
| Goldens `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt`, ggf. `telegram_briefing/*` | Neuerzeugung nach Freigabe |

Schätzung ~150–200 LoC App-Code, 4–5 Dateien (im Limit).

### Scope
- In: Orte-Telegram Langform (Versand + Vorschau, ein Pfad), Ausblick-Form mit Auswahl (wirkt auch Trip).
- Out: Telegram-Kurzform (= SMS), Mail, SMS, Premium-SMS, fester Trip-Ausblick ohne Auswahl.

### Empfehlung
Entwurf A: sichtbarer Stundenverlauf (Mail-Zellkette, Trip-Tabellenbreite) + gedrehter Ausblick mit deutschen Kurznamen.
Alternative B: Ausblick als Tageszeilen mit Kürzeln (konform zur PO-Regel #3705 „Tabelle → Kürzel"), bei vielen Werten mehrere Tabellen.
Kippende Entscheidung: Entwurf A weicht für die gedrehte Ausblick-Tabelle von der Regel „in Tabellen Kürzel" (#3705, ADR-0042) ab → braucht PO-Entscheid.

### Risiken
- Trip-Ausblick mit Auswahl ändert sich mit (gewollt, gleicher Baustein; Goldens).
- EN-Labels der gedrehten Tabelle müssen in ≤10 Zeichen passen.
- 4096 Zeichen je Ort: +~1000 Zeichen, unkritisch.
