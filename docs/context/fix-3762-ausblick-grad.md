# Context: fix-3762-ausblick-grad (Issue #3762)

## Request Summary
Im 3-Tages-Ausblick (Orte-Telegram, Trip-Mail Nur-Text/Kompakt, Trip-Telegram) stehen
Gradzahl und Prozent mit Leerzeichen vor der Einheit (`WDir 250 °`, `Rain% 60 %`,
`Cloud 70 %`). Alle übrigen Stellen (Orte-Übersicht seit #3707, `format_value`) schreiben
`250°`, `60%`, `4°C`. Soll: Ausblick schreibt dieselbe Form (Kanal-Parität, ADR-0095).
Der „-0“-Teil des Issues ist bereits mit #3707 erledigt: `_outlook_text` rundet seit
#3707 über `metric_format.round_text` (Zeile 463–464). Bleibt nur das Leerzeichen.

## Ursache (file:line)
- `src/output/renderers/compare_outlook_metric_ids.py:466` — `_outlook_text` hängt die
  Einheit immer mit Leerzeichen an: `f"{text} {unit}".strip()`.
- Diese Funktion ist die EINE Ausblick-Zelle für Trip und Orte
  (`format_outlook_value` → `outlook_zellen`, aufgerufen in
  `src/output/renderers/email/outlook.py:866`). Ein Fix wirkt in allen Kanälen.

## Bestehende Muster (dieselbe Regel liegt schon zweimal vor)
- `src/output/metric_format.py:97` `_NO_SPACE_UNITS = ("°C", "°", "%")`, angewandt in
  `format_value` (Zeile 159–162).
- `src/output/renderers/email/compare_html.py:844` `_fmt_metric` — Kopie der Regel als
  Literal-Tupel.
- Empfehlung: kleiner Helfer in `metric_format` (z. B. `mit_einheit(text, unit)`), den
  `format_value`, `_fmt_metric` und `_outlook_text` gemeinsam nutzen — dann gibt es die
  Regel genau einmal.

## Nicht betroffen / bewusst draußen
- `src/output/renderers/alert/render.py:87/164/1651` (Alarm-Texte) — eigenes Format,
  eigene Issues (#3744 Minuszeichen); nicht in diesem Umfang.
- `helpers.py:1640–1658` (Zusammenfassungstexte mit Einheit) — andere Stelle, nicht Ausblick.
- SMS: kein Ausblick, keine Einheiten mit Leerzeichen.

## Betroffene Tests / Golden-Dateien (werden neu erzeugt, nur Ausblickszeilen ändern sich)
- `tests/fixtures/einstellung_gleich_mail/trip_altbestand_golden.txt` (test_einstellung_gleich_mail_trip.py)
- `tests/fixtures/renderer_nachzug_3156/ac7_*` (test_3156_renderer_nachzug_roh_einfach.py)
- `tests/fixtures/golden_3237/trip_*.json` (test_3237_golden_vier_kanaele.py)
- `tests/fixtures/ein_vokabular_3101/versand_tabelle.golden.json`
- `tests/fixtures/feat_3373/versand_referenz.json` (test_einstellung_gleich_auslieferung.py)
- **NICHT ändern:** `tests/fixtures/telegram_orte_steckbrief/mitschrift_altformat.jsonl` —
  aufgezeichnete Altnachrichten als Validator-Eingabe (test_3710).

## Existing Specs
- `docs/specs/modules/fix_3703_3707_telegram_format.md` (Vorgänger, -0 und Orte-Übersicht)
- `docs/specs/modules/fix_2049_ausblick_darstellungsform.md` (Roh/Einfach im Ausblick)
- `docs/reference/telegram_format.md` (Version 1.22 nach #3707) — Ausblick-Beispiele prüfen
- `docs/reference/renderer_email_spec.md` — Ausblick-Beispiele prüfen

## Risiken
- Mail-Inhalt ändert sich ⇒ Renderer-Commit-Gate (Modus-Matrix-Test + Validator frisch grün).
- Validatoren (`.claude/hooks/*`) enthalten keine Annahme „Zahl Leerzeichen °/%“ (grep leer).
- Spaltenbreiten in Kompakt-/Nur-Text-Ausblick: Zelle wird 1 Zeichen kürzer; Ausrichtung
  läuft über Padding, also unkritisch, aber Golden-Vergleich zeigt es.

## Analysis

**Type:** Bugfix (Darstellung, Kanal-Parität ADR-0095).

**Ursache belegt:** `compare_outlook_metric_ids.py:466` `_outlook_text` → `f"{text} {unit}"`.
Reproduktion: Golden `renderer_nachzug_3156/ac7_trip_altbestand_plain.txt:50`
(`WDir 250 °  …  Cloud 70 %  …  Rain% 60 %`) gegen Orte-Übersicht/`format_value` (`250°`, `70%`).
„-0“: bereits durch #3707 behoben (`round_text` in Zeile 464) — nur per Test absichern.

### Affected Files
| Datei | Change | Grund |
|---|---|---|
| `src/output/metric_format.py` | MODIFY | neuer öffentlicher Helfer `mit_einheit(text, unit)` (Regel `_NO_SPACE_UNITS` an einer Stelle); `format_value` nutzt ihn |
| `src/output/renderers/compare_outlook_metric_ids.py` | MODIFY | `_outlook_text` nutzt `mit_einheit` statt `f"{text} {unit}"` |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_fmt_metric` nutzt `mit_einheit` statt Literal-Tupel (Duplikat entfernen) |
| `tests/tdd/test_3762_ausblick_einheit.py` | CREATE | rote Tests: Ausblick Trip (Nur-Text, Telegram) und Orte-Telegram ohne Leerzeichen vor °/%, kein „-0“ |
| Golden-Dateien (Liste oben) | MODIFY | neu erzeugen; nur Ausblickszeilen ändern sich |

**Scope/Risk:** 3 Quelldateien, ~15 LoC + Golden-Regeneration. Risiko mittel-niedrig:
reine Darstellung, aber Mail-Inhalt aller Ausblick-Kanäle (Renderer-Gate, Validatoren).
Einheiten mit Leerzeichen (`km/h`, `mm`, `km`, `m`) bleiben unverändert.

### Technical Approach
1. `mit_einheit(text, unit)`: leer → `text`; `unit in _NO_SPACE_UNITS` → `text+unit`; sonst `text unit`.
2. Drei Aufrufer darauf umstellen (Verhalten von `format_value`/`_fmt_metric` byte-gleich).
3. Golden-Dateien über die jeweiligen Testpfade neu erzeugen, Diff auf Ausblickszeilen prüfen.
4. Doku `telegram_format.md` (Ausblick-Beispiel, Version 1.23) nachziehen, falls Beispiel betroffen.

**Dependencies:** `outlook.py:866` (Trip+Orte-Mail-Ausblick), `comparison.py` (Orte-Telegram-Ausblick) — beide über `format_outlook_value`/`outlook_zellen`.

**Open Questions:** keine. Prozent ohne Leerzeichen folgt der bestehenden Regel (`format_value`, #3707) und dem Issue-Text („Rain%: 70 %“ als Fehler genannt).
