# Context: fix-3589-tg-ausblick-gewitter-en (Issue #3589)

## Request Summary

Englische Telegram-Nachricht (Normalstil) zeigt im 3-Tages-Ausblick den Gewitterteil deutsch
(`⚡mittel@13 · CAPE, Blitzdichte`). Soll: Kontosprache (`⚡medium@13 · CAPE, Lightning density`).
Betrifft Orte-Telegram (`render_compare_telegram`) UND Trip-Telegram (`narrow.py`), weil beide
denselben Zeilenbau `narrow._outlook_lines` nutzen (EIN Code, Trip/Compare-Teilung).

## Reproduktion (belegt 2026-11-30)

`render_compare_telegram(build_result(mit_fehlerort=False), enabled_metrics=KANAL_METRIKEN[:5],
preset_name=PRESET_NAME, lang="en", outlook_enabled=True, preset=_preset())` unter
`freeze_time(JETZT_UTC)` liefert für Lienz `Fri  7/12°C  R1.8@13  SW28  ⚡mittel@13 · CAPE,` /
`Blitzdichte` (Fixture `tests/helpers/vergleichs_mail_fixture.py`).

## Root Cause (mit Code-Stellen)

1. `src/output/renderers/narrow.py:752` und `:762` — `format_trend_tokens(stage, ampel=ampel)` ohne
   `lang` → Default `"de"`: `thunder_day_token` (Stufenwort über `_thunder_map(lang)`,
   `helpers.py:1068`) und `thunder_day_origin` (`thunder_signal_label(s, lang=lang)`,
   `helpers.py:1145`) werden deutsch gebaut.
2. `src/output/renderers/email/thunder_branch.py:243-260` — `thunder_cell_telegram(tok, stage)` hat
   keinen `lang`-Parameter; der Nicht-Tag-Zweig ruft `_tagesteil(..., lang="de")` fest
   (Kommentar „Issue #2665: Telegram-Kurzform bleibt sprachunabhaengig deutsch").

Die Hauptzeile des Ortes ist korrekt englisch (andere Quelle: `outlook_zellen`/Zeilentexte mit `lang`).

## Orte-Mail (im Issue offen gelassen) — geprüft, nicht betroffen

`render_mail(lang="en")` enthält weder „mittel", „Blitzdichte", „leicht" noch „hoch". Die Mail-Pfade
(`outlook.py:172`, `:375`, `:250`, `:399-408`) rufen `format_trend_tokens(..., lang=lang)` und
`thunder_cell_html/plain(..., lang=lang)` bereits mit Sprache.

## Frühere Entscheidung, die hier aufgehoben wird

- Spec `docs/specs/modules/i18n_p3_briefing_compact_plain_2665.md` Z. 43: „Telegram-Zelle
  (`thunder_cell_telegram`) bleibt auf dem rohen Token" — Umfangsgrenze von P3 (Telegram sollte mit
  P7 umgestellt werden, Z. 21/33), wurde in P7 nicht nachgezogen.
- Spec `i18n_skalenwoerter_lang_2784.md` AC-5 / Known Limitations: „bleibt bewusst deutsch,
  keine stille Umkehr ohne neue Entscheidung"; Test `tests/tdd/test_2784_skalenwoerter_lang.py:125`
  (`test_ac5_ausblick_gewitterzelle_bleibt_deutsch`) schreibt das fest.
- Doku `docs/reference/telegram_format.md:110`: „Bewusst deutsch bleibt der Gewitterteil der
  Ausblick-Zeile (Entscheidung #2665)."
- **Maßgeblich:** ADR-0104 Nr. 5 + Präzisierung 2026-10-31 (PO): nur die Kurzform (SMS,
  Premium-SMS, Telegram-Kurzstil = `report.sms_text`, läuft nie durch `narrow.py`) ist
  sprachunabhängig; Telegram-Normalstil folgt der Nutzersprache. Stufenwort und Auslöser sind
  Nutzertext (Katalog-/Tabellenwörter), keine Protokoll-Kürzel. Die #2665-Ausnahme widerspricht der
  ADR, #3589 stellt die ADR-Konformität her → keine neue ADR, aber ausdrückliche Aufhebung in Doku
  und Spec (keine stille Umkehr).

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/narrow.py` (`_outlook_lines`, Z. 727-786) | Zeilenbau Telegram-Ausblick (Trip + Orte) |
| `src/output/renderers/email/thunder_branch.py` (`thunder_cell_telegram`, Z. 243) | Gewitterteil Telegram |
| `src/output/renderers/comparison.py:961` (`_telegram_outlook_lines`) | Orte-Aufrufer, reicht `lang` schon |
| `src/output/renderers/email/helpers.py:997` (`format_trend_tokens`) | Token mit `lang` |
| `tests/tdd/test_2784_skalenwoerter_lang.py:125` | Wächter für alte Entscheidung → umdrehen |
| `tests/golden/telegram_briefing/briefing_normalstil.en.txt` | EN-Golden (Ausblick zeigt `⚡–`, prüfen) |
| `tests/test_i18n_ratsche_narrow_telegram.py` | Ratsche: EN-Telegram ohne deutsche Nutzertexte |
| `docs/reference/telegram_format.md:110` | Doku-Satz „bewusst deutsch" |

## Risks

- Renderer-Mail-Gate: `thunder_branch.py` liegt unter `src/output/renderers/email/` → Commit braucht
  frischen Modus-Matrix-Test + Mail-Validator (Gate auf iMac seit #3503 erfüllbar).
- `format_trend_tokens(lang=en)` könnte weitere Token-Felder (precip_str/wind_str) ändern → EN-Goldens
  prüfen; DE byte-gleich halten.
- Telegram-Breite: Englisch „Lightning density" ist länger als „Blitzdichte" → Umbruch bleibt
  Wort-Umbruch (#3594 behandelt den Umbruch separat, nicht hier).

## Analysis

**Type:** Bugfix (Sprachfehler, Telegram-Normalstil).

**Affected Files:**

| Datei | Change | Begründung |
|---|---|---|
| `src/output/renderers/narrow.py` | MODIFY | `_outlook_lines`: `lang=lang` an beide `format_trend_tokens`-Aufrufe und an `thunder_cell_telegram` |
| `src/output/renderers/email/thunder_branch.py` | MODIFY | `thunder_cell_telegram(tok, stage, *, lang="de")`; Nicht-Tag-Zweig `_tagesteil(..., lang=lang)` statt fest `"de"`, Kommentar #2665 ersetzen |
| `tests/tdd/test_3589_tg_ausblick_gewitter_en.py` | CREATE | rote Nutzersicht-Tests: Orte-Telegram EN (Fixture aus Issue) und Trip-Telegram EN, DE byte-gleich |
| `tests/tdd/test_2784_skalenwoerter_lang.py` | MODIFY | `test_ac5_ausblick_gewitterzelle_bleibt_deutsch` umdrehen (EN → `⚡medium`), Verweis #3589 |
| `docs/reference/telegram_format.md` | MODIFY | Satz „Bewusst deutsch bleibt der Gewitterteil …" ersetzen; Änderungshistorie |

`format_trend_tokens` ändert mit `lang` nur Gewitter-Felder (`_thunder_map(lang)`, `thunder_signal_label`),
keine Temperatur-/Regen-/Wind-Token → keine Nebenwirkung auf übrige Ausblick-Teile.

**Scope/Risk:** ~15 LoC Code, ~60 LoC Tests, Doku. Risiko niedrig-mittel: DE-Ausgabe muss
byte-gleich bleiben (DE-Goldens `briefing_normalstil.de.txt`, Orte-Goldens). Renderer-Mail-Gate greift
wegen `thunder_branch.py`.

**Technical Approach:** Sprache durchreichen (kein neuer Katalogeintrag: Wörter existieren schon in
`_thunder_map("en")` und `THUNDER_SIGNAL_LABEL_EN`). Kurzstil unberührt (sendet `sms_text`, läuft nie
durch `narrow.py`).

**Dependencies:** Aufrufer von `thunder_cell_telegram`: nur `narrow._outlook_lines` (2×). Aufrufer
von `narrow._outlook_lines`: Trip-Telegram (`narrow.py:1052`) und Orte-Telegram (`comparison.py:979`),
beide reichen `lang` bereits.

**Open Questions:** keine (Entscheidung nach ADR-0104 Nr. 5 / Präzisierung 2026-10-31; die
#2665-Ausnahme wird ausdrücklich aufgehoben, nicht still).
