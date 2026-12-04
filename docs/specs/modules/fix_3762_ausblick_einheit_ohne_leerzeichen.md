---
entity_id: fix_3762_ausblick_einheit_ohne_leerzeichen
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3762-ausblick-grad
tags: [ausblick, einheiten, kanal-paritaet, "#3762"]
---

# Fix #3762: 3-Tages-Ausblick schreibt °, °C und % ohne Leerzeichen

## Approval

- [ ] Approved

## Purpose

Der 3-Tages-Ausblick schreibt Zahl und Einheit bei °, °C und % mit Leerzeichen (`250 °`, `60 %`), alle anderen Stellen (Orte-Übersicht, `format_value`) ohne (`250°`, `60%`). Der Ausblick soll dieselbe Form nutzen (Kanal-Parität, ADR-0095), und die Regel „welche Einheiten ohne Leerzeichen“ soll nur noch an einer Stelle stehen. Vorgänger: `fix_3703_3707_telegram_format.md`.

## Source

- **File:** `src/output/renderers/compare_outlook_metric_ids.py`
- **Identifier:** `_outlook_text` (Zeile 466, `f"{text} {unit}".strip()`); neuer Helfer `mit_einheit` in `src/output/metric_format.py`

Schicht: Python-Core (`src/output/`). Kein Trip/Vergleich-Pendant-Problem: `_outlook_text` ist bereits die eine gemeinsame Ausblick-Zelle für Trip und Orte. Kanäle: Ausblick erscheint in E-Mail und Telegram (SMS und Premium-SMS haben keinen Ausblick, keine Änderung).

## Estimated Scope

- **LoC:** ~15 Quellcode plus Golden-Neuerzeugung
- **Files:** 3 Quelldateien, 1 neue Testdatei, Golden-Dateien, 2 Referenz-Docs
- **Effort:** low

## Scope

- **In:** 3-Tages-Ausblick in Trip-Mail (HTML, Nur-Text, Kompakt), Trip-Telegram, Orte-Mail, Orte-Telegram, jeweils de und en; Zusammenführung der Einheiten-Regel in `mit_einheit`.
- **Out:** Alarm-Texte (`alert/render.py`, z. B. #3744), Zusammenfassungstexte in `helpers.py`, SMS/Premium-SMS (kein Ausblick), aufgezeichnete Altnachrichten.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/metric_format.py` (`format_value`, `_NO_SPACE_UNITS`, `round_text`) | module | bestehende Regel, wird zum öffentlichen Helfer `mit_einheit` |
| `src/output/renderers/email/compare_html.py` (`_fmt_metric`) | module | Orte-Übersicht, Duplikat der Regel wird entfernt |
| `src/output/renderers/email/outlook.py` (Zeile 866, `outlook_zellen`) | module | Ausblick Trip- und Orte-Mail |
| `src/output/renderers/comparison.py` | module | Ausblick Orte-Telegram |
| `docs/specs/modules/fix_3703_3707_telegram_format.md` | spec | Vorgänger (-0, Orte-Übersicht) |

## Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/metric_format.py` | MODIFY | neuer öffentlicher Helfer `mit_einheit(text, unit)`; `format_value` nutzt ihn |
| `src/output/renderers/compare_outlook_metric_ids.py` | MODIFY | `_outlook_text` nutzt `mit_einheit` |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_fmt_metric` nutzt `mit_einheit`, Literal-Tupel entfällt |
| `tests/tdd/test_3762_ausblick_einheit.py` | CREATE | Tests je Kanal, de und en |
| `tests/fixtures/einstellung_gleich_mail/trip_altbestand_golden.txt` | MODIFY | neu erzeugen, nur Ausblickszeilen |
| `tests/fixtures/renderer_nachzug_3156/ac7_*` | MODIFY | neu erzeugen |
| `tests/fixtures/golden_3237/trip_*.json` | MODIFY | neu erzeugen |
| `tests/fixtures/ein_vokabular_3101/versand_tabelle.golden.json` | MODIFY | neu erzeugen |
| `tests/fixtures/feat_3373/versand_referenz.json` | MODIFY | neu erzeugen |
| `docs/reference/telegram_format.md`, `docs/reference/renderer_email_spec.md` | MODIFY | Ausblick-Beispiele nachziehen (Version 1.23) |

**Nicht ändern:** `tests/fixtures/telegram_orte_steckbrief/mitschrift_altformat.jsonl` (aufgezeichnete Altnachrichten als Validator-Eingabe); Alarm-Texte (`alert/render.py`, eigene Issues); Zusammenfassungstexte in `helpers.py`.

## Implementation Details

1. `mit_einheit(text, unit)`: leere Einheit liefert `text`; Einheit in `_NO_SPACE_UNITS` (`°C`, `°`, `%`) liefert `text+unit`; sonst `text unit`.
2. `format_value`, `_fmt_metric` und `_outlook_text` rufen nur noch diesen Helfer auf; Verhalten von `format_value` und `_fmt_metric` bleibt byte-gleich.
3. Golden-Dateien über ihre Testpfade neu erzeugen; der Diff darf nur Ausblickszeilen enthalten.
4. Das „-0“ ist seit #3707 über `round_text` erledigt und wird nur per Test abgesichert.

## Expected Behavior

- **Input:** Ausblick-Zelle mit Zahl und Einheit.
- **Output:** `250°`, `4°C`, `60%`; unverändert `15 km/h`, `2 mm`, `12 km`.
- **Side effects:** Mail-Inhalt ändert sich, daher Renderer-Commit-Gate (Modus-Matrix-Test und Validator frisch grün).

## Acceptance Criteria

- **AC-1:** Given ein Trip mit 3-Tages-Ausblick und Windrichtung, Bewölkung und Regenwahrscheinlichkeit / When die Trip-Mail im Nur-Text- bzw. Kompaktformat erzeugt wird (Deutsch und lang=en) / Then stehen die Werte als `250°`, `70%`, `60%` ohne Leerzeichen vor der Einheit.
  - Test: Trip-Mail rendern, Ausblickszeilen auslesen und auf Zahl direkt vor ° bzw. % prüfen, in beiden Sprachen.

- **AC-2:** Given derselbe Trip / When das Trip-Telegram mit 3-Tages-Ausblick erzeugt wird (de und en) / Then enthält der Ausblick `°`, `°C` und `%` ohne Leerzeichen zwischen Zahl und Einheit.
  - Test: Telegram-Nachricht rendern und Ausblickszeilen prüfen.

- **AC-3:** Given ein Ortsvergleich mit 3-Tages-Ausblick / When der Orte-Telegram-Steckbrief erzeugt wird (de und en) / Then stehen Grad- und Prozentwerte im Ausblick ohne Leerzeichen, passend zur Orte-Übersicht derselben Nachricht.
  - Test: Orte-Telegram rendern, Ausblickswerte mit der Übersichtsform (`format_value`) vergleichen.

- **AC-4:** Given ein Ortsvergleich mit 3-Tages-Ausblick / When die Orte-Mail erzeugt wird (de und en) / Then zeigt die Ausblick-Tabelle `°`, `°C` und `%` ohne Leerzeichen, wie die Vergleichstabelle darüber.
  - Test: Orte-Mail rendern, Zellen der Ausblick-Tabelle auslesen.

- **AC-5:** Given ein Ausblick mit Wind, Niederschlag und Entfernung / When er in einem der Kanäle erzeugt wird / Then behalten `km/h`, `mm` und `km` ihr Leerzeichen (`15 km/h`, `2 mm`).
  - Test: Ausblick rendern und Zellen mit Einheiten außerhalb von °, °C, % prüfen.

- **AC-6:** Given Werte, die auf null abrunden (z. B. -0,3 °C) / When sie im Ausblick erscheinen / Then steht dort `0°C` und niemals `-0`.
  - Test: Ausblick mit Wert -0,3 rendern und auf Abwesenheit von `-0` prüfen.

- **AC-7:** Given die Regel, welche Einheiten ohne Leerzeichen geschrieben werden / When Übersicht, Vergleichstabelle und Ausblick Zahl plus Einheit zusammensetzen / Then liefern alle denselben Text für denselben Wert, und die Regel existiert nur an einer Stelle (`mit_einheit`).
  - Test: Für jede Einheit (`°`, `°C`, `%`, `km/h`, `mm`, `km`) liefern `format_value`, `_fmt_metric` und der Ausblick denselben Text; Mutation der Regel an einer Stelle färbt alle drei rot.

## Test Plan

- **Kern-Schicht (deterministisch):** `tests/tdd/test_3762_ausblick_einheit.py` rendert die echten Renderer mit Fixture-Wetterdaten (kein Mock) für AC-1 bis AC-7, de und en; vorher rot gegen den heutigen Stand (AC-1 bis AC-4, AC-7).
- **Golden-Tests:** die in „Affected Files“ genannten Golden-Dateien werden neu erzeugt; der Diff enthält nur Ausblickszeilen.
- **Live (Phase 7, Staging):** Trip-Briefing-Mail über `briefing_mail_validator.py`, Orte-Mail über `email_spec_validator.py`, Telegram-Live-Versand Orte und Trip mit Sichtprüfung der Ausblickszeilen.

## Definition of Done

- AC-1 bis AC-7 durch Tests grün belegt, Mutationsprobe des Adversary ohne unbewachte Verfälschung.
- Golden-Diff nur in Ausblickszeilen, Validatoren gegen echt zugestellte Staging-Mail grün, Telegram-Live-Nachricht geprüft.
- Referenz-Docs nachgezogen, Produktion ausgeliefert, Selftest Exit 0, Issue #3762 geschlossen.

## Known Limitations

- Aufgezeichnete Altnachrichten (`mitschrift_altformat.jsonl`) behalten bewusst das alte Format.
- Alarm-Texte bleiben unberührt (eigene Issues, z. B. #3744).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Folgt ADR-0095 (Kanal-Parität) und der bestehenden Regel aus #3707; keine neue Entscheidung nötig.

## Changelog

- 2026-12-04: Initial spec created (Issue #3762)
