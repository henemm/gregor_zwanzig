---
entity_id: i18n_tg_ausblick_gewitter_3589
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-3589-tg-ausblick-gewitter-en
tags: [i18n, telegram, ausblick, gewitter, adr-0104]
---

# Telegram-Ausblick: Gewitterteil folgt der Kontosprache (#3589)

## Approval

- [ ] Approved

## Purpose

Die Telegram-Nachricht im Normalstil zeigt im 3-Tages-Ausblick den Gewitterteil auch für englische Konten deutsch (`⚡mittel@13 · CAPE, Blitzdichte`). Der Fix reicht die Kontosprache bis in den Ausblick-Zeilenbau durch, sodass Orte- und Trip-Telegram `⚡medium@13 · CAPE, Lightning density` zeigen, und stellt damit die Konformität mit ADR-0104 Nr. 5 her.

## Source

- **File:** `src/output/renderers/narrow.py`
- **Identifier:** `_outlook_lines` (Z. 727-786); zweite Stelle: `src/output/renderers/email/thunder_branch.py`, `thunder_cell_telegram` (Z. 243-260)

Schicht: Python-Core (`src/output/renderers/`). Kein Frontend, keine Go-API.

Querschnitts-Prüfpunkte:

- **Trip/Ortsvergleich-Teilung:** Beide Kanäle nutzen bereits denselben Zeilenbau `narrow._outlook_lines` (Aufrufer: Trip-Telegram `narrow.py:1052`, Orte-Telegram `comparison.py:979`, beide reichen `lang` schon). Der Fix ist EIN Code, keine Neuanlage und kein Pendant.
- **Mandantentrennung:** Keine Nutzerdaten bewegt; die Sprache kommt wie bisher vom Konto (`language`).
- **Kanäle:** Betroffen ist nur Telegram im Normalstil. E-Mail ist geprüft und nicht betroffen (Mail-Pfade `outlook.py:172`, `:250`, `:375`, `:399-408` übergeben `lang` bereits). SMS, Premium-SMS und Telegram-Kurzstil (`report.sms_text`, läuft nie durch `narrow.py`) bleiben unverändert und sprachunabhängig.

## Scope

**Im Umfang:** Gewitterteil (Stufenwort und Auslöser) der Ausblick-Zeile im Telegram-Normalstil, Orte und Trip, folgt der Kontosprache. Aufhebung der #2665-Ausnahme in Test und Doku.

**Nicht im Umfang:** Zeilenumbruch und Regen-Darstellung des Ausblicks (#3594), Orte-Mail (geprüft, nicht betroffen), Kurzform/SMS/Premium-SMS (sprachunabhängig, ADR-0104 Präzisierung 2026-10-31).

## Estimated Scope

- **LoC:** ca. +15/-5 Code, ca. +60 Tests, Doku
- **Files:** 5
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/narrow.py` | MODIFY | `_outlook_lines`: `lang=lang` an beide `format_trend_tokens`-Aufrufe (Z. 752, 762) und an `thunder_cell_telegram` |
| `src/output/renderers/email/thunder_branch.py` | MODIFY | `thunder_cell_telegram(tok, stage, *, lang="de")`; Nicht-Tag-Zweig `_tagesteil(..., lang=lang)` statt fest `"de"`; Kommentar zu #2665 ersetzen |
| `tests/tdd/test_3589_tg_ausblick_gewitter_en.py` | CREATE | Nutzersicht-Tests mit echtem Renderer: Orte-Telegram EN, Trip-Telegram EN, DE byte-gleich |
| `tests/tdd/test_2784_skalenwoerter_lang.py` | MODIFY | `test_ac5_ausblick_gewitterzelle_bleibt_deutsch` (Z. 125) ausdrücklich umdrehen, Verweis #3589 |
| `docs/reference/telegram_format.md` | MODIFY | Z. 110: statt „Bewusst deutsch (#2665)" die Kontosprache mit Verweis #3589 und ADR-0104 Nr. 5; Änderungshistorie |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `format_trend_tokens` (`src/output/renderers/email/helpers.py:997`) | function | Baut Ausblick-Token; nimmt `lang` bereits an, ändert damit nur Gewitter-Felder |
| `_thunder_map(lang)` (Aufruf `helpers.py:1068`, Definition `helpers.py:983`) | function | Stufenwort (`medium`/`mittel`) für `thunder_day_token` |
| `thunder_signal_label` / `THUNDER_SIGNAL_LABEL_EN` (Aufruf `helpers.py:1145`, Definition `src/app/thunder_scale.py:143`/`:152`) | function/const | Auslöser-Bezeichnung (`Lightning density`); Wörter existieren schon, kein neuer Katalogeintrag |
| `_tagesteil` (`thunder_branch.py`) | function | Nicht-Tag-Zweig der Gewitterzelle, bekommt `lang` |
| `comparison._telegram_outlook_lines` (`comparison.py:961`) | function | Orte-Aufrufer, reicht `lang` schon |
| `tests/helpers/vergleichs_mail_fixture.py` | test fixture | Fixture `build_result`, `PRESET_NAME`, `KANAL_METRIKEN`, `JETZT_UTC` für den Orte-Repro |
| ADR-0104 Nr. 5 + Präzisierung 2026-10-31 | Entscheidung | Nur Kurzform ist sprachunabhängig, Telegram-Normalstil folgt der Nutzersprache |

## Implementation Details

Root Cause:

1. `narrow.py:752` und `:762` rufen `format_trend_tokens(stage, ampel=ampel)` ohne `lang`; der Default `"de"` baut `thunder_day_token` und `thunder_day_origin` deutsch.
2. `thunder_branch.py:243-260`: `thunder_cell_telegram(tok, stage)` hat keinen `lang`-Parameter; der Nicht-Tag-Zweig ruft `_tagesteil(..., lang="de")` fest (Kommentar „Issue #2665: Telegram-Kurzform bleibt sprachunabhaengig deutsch").

Ansatz: Sprache durchreichen. `lang` an beide `format_trend_tokens`-Aufrufe und an `thunder_cell_telegram`; dort `lang` an `_tagesteil` weitergeben. Default `"de"` bleibt, damit DE-Ausgabe byte-gleich bleibt. Kein neuer Katalogeintrag. Der Kurzstil bleibt unberührt, weil er `report.sms_text` sendet und nie durch `narrow.py` läuft.

Renderer-Mail-Gate: `thunder_branch.py` liegt unter `src/output/renderers/email/`. Der Commit braucht daher frischen Modus-Matrix-Test und frisch grünen Mail-Validator (Gate seit #3503 auf dem iMac erfüllbar). Keine Änderung an Gate-Konfiguration, keine menschliche Sperre (override) nötig.

## Expected Behavior

- **Input:** Telegram-Normalstil (Orte und Trip), Ausblick mit Gewitter-Stufe und Auslösern, Kontosprache `en` oder `de`.
- **Output:** EN: `⚡medium@13 · CAPE, Lightning density`; DE: unverändert `⚡mittel@13 · CAPE, Blitzdichte`.
- **Side effects:** keine.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Vergleich mit englischer Kontosprache und einem Ort mit Gewitter „mittel" und den Auslösern CAPE und Blitzdichte / When die Orte-Telegram-Nachricht gerendert wird / Then enthält die Ausblick-Zeile (über den Zeilenumbruch hinweg gelesen) `⚡medium@13 · CAPE, Lightning density` und im Ausblick steht weder „mittel" noch „Blitzdichte".
  - Test: Echter Renderer, kein Mock. `render_compare_telegram(build_result(mit_fehlerort=False), enabled_metrics=KANAL_METRIKEN[:5], preset_name=PRESET_NAME, lang="en", outlook_enabled=True, preset=_preset())` unter `freeze_time(JETZT_UTC)` mit Fixture `tests/helpers/vergleichs_mail_fixture.py`; Ausblick-Zeilen für Lienz zusammengesetzt (Umbruch entfernt) und geprüft.

- **AC-2:** Given ein Trip-Briefing mit englischer Kontosprache im Telegram-Normalstil und einer Ausblick-Gewitterzelle, auch im Nicht-Tag-Zweig ohne Stundenreihe mit `thunder="MED"` / When die Trip-Telegram-Nachricht gerendert wird / Then zeigt die Gewitterzelle das englische Stufenwort (`⚡medium`) und kein deutsches Stufenwort.
  - Test: Echter Trip-Telegram-Renderer (`narrow.py`), zwei Fälle: mit Stundenreihe und ohne Stundenreihe (`thunder="MED"`); geprüft wird der Ausblick-Text.

- **AC-3:** Given Kontosprache Deutsch / When Orte-Telegram und Trip-Telegram im Normalstil gerendert werden / Then ist die Ausgabe byte-gleich zu der von heute (`⚡mittel@13 · CAPE, Blitzdichte`).
  - Test: Bestehende DE-Goldens (u. a. `tests/golden/telegram_briefing/briefing_normalstil.de.txt` und Orte-Goldens) bleiben unverändert grün; zusätzlich ein DE-Vergleich im neuen Test.

- **AC-4:** Given der Kurzstil bzw. die SMS-Kurzform (SMS, Premium-SMS, Telegram-Kurzstil) / When das Briefing mit englischer und deutscher Kontosprache gerendert wird / Then bleibt `sms_text` byte-gleich zu heute, weil die Kurzform sprachunabhängig ist und nicht durch `narrow.py` läuft.
  - Test: Echter Renderer; `report.sms_text` vor und nach dem Fix verglichen (bestehende SMS-/Kurzstil-Goldens grün).

- **AC-5:** Given der bisherige Wächter-Test `test_ac5_ausblick_gewitterzelle_bleibt_deutsch` und der Doku-Satz in `docs/reference/telegram_format.md` / When die Entscheidung #2665 ausdrücklich aufgehoben wird / Then prüft der umgedrehte Test (`tests/tdd/test_2784_skalenwoerter_lang.py:125`) für EN `⚡medium`, und `telegram_format.md:110` nennt statt „bewusst deutsch (#2665)" die Kontosprache mit Verweis auf #3589 und ADR-0104 Nr. 5.
  - Test: Umgedrehter Test läuft mit echtem Renderer grün. Der Doku-Satz ist als Dokumentation markiert (`# doc-compliance-test`), kein Verhaltensnachweis. Die Ratsche `tests/test_i18n_ratsche_narrow_telegram.py` (EN-Telegram ohne deutsche Nutzertexte) bleibt grün.

## Test Plan

- **Neu:** `tests/tdd/test_3589_tg_ausblick_gewitter_en.py` — AC-1 (Orte-Telegram EN, Repro aus dem Issue), AC-2 (Trip-Telegram EN, mit und ohne Stundenreihe), AC-3 (DE-Vergleich), vor dem Fix rot für EN.
- **Umgedreht:** `tests/tdd/test_2784_skalenwoerter_lang.py::test_ac5_…` (AC-5).
- **Bestand grün:** `tests/golden/test_telegram_briefing_golden.py`, `tests/golden/test_vergleichs_mail_golden.py`, `tests/golden/test_sms_golden.py`, `tests/test_i18n_ratsche_narrow_telegram.py`, `tests/tdd/test_issue_811_mode_matrix.py` (Renderer-Gate).
- **Staging:** Orte-Telegram eines englischen Prüfkontos im 3-Tages-Ausblick ohne „mittel"/„Blitzdichte".

## Definition of Done

- AC-1 bis AC-5 erfüllt; neue Tests vorher rot, nachher grün.
- DE-Goldens und Kurzform byte-gleich; Renderer-Mail-Gate (Modus-Matrix-Test + Mail-Validator) frisch grün.
- Adversary mit Mutationsprobe VERIFIED; alle 6 CI-Checks am PR grün.
- Staging-Verifikation bestanden, Prod-Deploy mit Selftest-Exit 0, #3589 geschlossen.

## Known Limitations

- Der Zeilenumbruch des Gewitterzusatzes (englisch „Lightning density" ist länger als „Blitzdichte") und die uneinheitliche Regen-Darstellung sind #3594, nicht Teil dieses Fixes. Der Umbruch bleibt ein Wort-Umbruch.
- Orte-Mail ist geprüft und nicht betroffen (`render_mail(lang="en")` enthält weder „mittel", „Blitzdichte", „leicht" noch „hoch"); keine Änderung dort.
- Der EN-Golden `briefing_normalstil.en.txt` zeigt im Ausblick `⚡–`; er ist beim Umsetzen zu prüfen und nur anzupassen, falls er die Gewitterzelle tatsächlich enthält.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (bezieht sich auf ADR-0104 Nr. 5 und die Präzisierung 2026-10-31)
- **Rationale:** Der Fix stellt die ADR-0104-Konformität her, er ändert keine Entscheidung. Nach ADR-0104 ist nur die Kurzform sprachunabhängig; Stufenwort und Auslöser im Telegram-Normalstil sind Nutzertext, keine Protokoll-Kürzel. Die Ausnahme aus `i18n_p3_briefing_compact_plain_2665.md` (Z. 43, Umfangsgrenze von P3, in P7 nicht nachgezogen) und `i18n_skalenwoerter_lang_2784.md` (AC-5 / Known Limitations) widersprach der ADR. Sie wird hier ausdrücklich, nicht still aufgehoben: durch diese Spec, den umgedrehten Wächter-Test und den geänderten Doku-Satz.

## Changelog

- 2026-11-30: Initial spec created (Issue #3589)
